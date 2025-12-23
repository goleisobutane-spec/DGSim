"""
Gas Properties Calculator using thermo library (PRMIX)

Units:  
- Pressure: bar
- Temperature: °C
- Flow:  kg/s
- Internal calculations: Pa, K (convert at boundaries)

Author: mgole1031
Date: 2025-12-23
"""

import numpy as np
from pathlib import Path

# Try to import thermo
try:  
    from thermo import ChemicalConstantsPackage, PRMIX, CEOSGas, CEOSLiquid, FlashPureVLS
    from thermo.interaction_parameters import IPDB
    THERMO_AVAILABLE = True
except ImportError:
    THERMO_AVAILABLE = False
    print("⚠️  thermo library not available!  Install with: pip install thermo")


class GasPropertiesCalculator:  
    """
    High-performance gas properties calculator using PRMIX EOS
    
    Features:
    - Peng-Robinson EOS for Z, density, enthalpy
    - Transport properties (μ, Cp, k)
    - Component mixing rules
    - Caching for performance
    """
    
    def __init__(self, component_list_path: str = None):
        """
        Initialize calculator
        
        Args:
            component_list_path: Path to list.comp file (optional)
        """
        
        if not THERMO_AVAILABLE:  
            raise RuntimeError("thermo library required!  Install:  pip install thermo")
        
        # Load component list
        if component_list_path is None:  
            component_list_path = Path(__file__).parent.parent / "data" / "list.comp"
        
        self.available_components = self.load_component_list(component_list_path)
        
        # Cache for flashers (one per composition)
        self.flasher_cache = {}
        
        # Constants
        self.R = 8314.4621  # J/(kmol·K)
        
        print(f"✅ Gas properties calculator initialized with {len(self.available_components)} components")
    
    def load_component_list(self, filepath: Path) -> list:
        """Load component names from list.comp"""
        filepath = Path(filepath)
        
        if not filepath.exists():
            raise FileNotFoundError(f"Component list not found: {filepath}")
        
        with open(filepath, 'r') as f:
            components = [line.strip() for line in f if line.strip()]
        
        return components
    
    def create_flasher(self, components: list, mole_fractions: list):
        """
        Create PRMIX flasher for given composition
        
        Args:
            components: List of component names
            mole_fractions:  Mole fractions (must sum to 1.0)
            
        Returns:
            (flasher, constants) tuple
        """
        
        # Normalize mole fractions
        mole_fractions = np.array(mole_fractions)
        if np.sum(mole_fractions) > 0:
            mole_fractions = mole_fractions / np.sum(mole_fractions)
        else:
            raise ValueError("Mole fractions sum to zero!")
        
        # Create cache key
        cache_key = tuple(components) + tuple(mole_fractions.tolist())
        
        # Check cache
        if cache_key in self.flasher_cache:
            return self.flasher_cache[cache_key]
        
        # Validate components
        for comp in components:
            if comp not in self.available_components:
                raise ValueError(f"Component '{comp}' not in list.comp!")
        
        # Create constants package
        try:
            constants, correlations = ChemicalConstantsPackage.from_IDs(components)
        except Exception as e: 
            raise RuntimeError(f"Failed to load component data: {e}")
        
        # Get interaction parameters
        try:
            kijs = IPDB.get_ip_asymmetric_matrix('ChemSep PR', constants.CASs, 'kij')
        except: 
            # If no interaction parameters available, use zeros
            kijs = [[0.0] * len(components) for _ in range(len(components))]
        
        # Create EOS
        eos_kwargs = dict(
            Tcs=constants.Tcs,
            Pcs=constants.Pcs,
            omegas=constants.omegas,
            kijs=kijs
        )
        
        # Reference conditions
        T_ref = 298.15  # K
        P_ref = 101325.0  # Pa
        
        # Create gas and liquid EOS
        gas = CEOSGas(
            PRMIX, 
            eos_kwargs, 
            HeatCapacityGases=correlations.HeatCapacityGases,
            T=T_ref, 
            P=P_ref, 
            zs=mole_fractions.tolist()
        )
        
        liquid = CEOSLiquid(
            PRMIX, 
            eos_kwargs, 
            HeatCapacityGases=correlations.HeatCapacityGases,
            T=T_ref, 
            P=P_ref, 
            zs=mole_fractions.tolist()
        )
        
        # Create flasher
        flasher = FlashPureVLS(
            constants, 
            correlations, 
            gas=gas, 
            liquids=[liquid], 
            solids=[]
        )
        
        # Cache it
        self.flasher_cache[cache_key] = (flasher, constants)
        
        return flasher, constants
    
    def calculate_properties(self, P_bar: float, T_C: float, 
                           components: list, mole_fractions: list) -> dict:
        """
        Calculate all gas properties at given conditions
        
        Args:  
            P_bar:  Pressure [bar]
            T_C: Temperature [°C]
            components: List of component names
            mole_fractions:  Mole fractions
            
        Returns:  
            dict with keys:
                - MW:  Molecular weight [g/mol]
                - Z: Compressibility factor
                - rho:  Density [kg/m³]
                - mu:  Viscosity [Pa·s]
                - gamma: Specific heat ratio (Cp/Cv)
                - Cp: Specific heat [J/kg/K]
                - k: Thermal conductivity [W/m/K]
                - H: Enthalpy [J/kg]
        """
        
        # Convert to SI
        P_Pa = P_bar * 1e5
        T_K = T_C + 273.15
        
        # Get flasher
        flasher, constants = self.create_flasher(components, mole_fractions)
        
        # Normalize mole fractions again (for flash)
        mole_fractions = np.array(mole_fractions)
        mole_fractions = mole_fractions / np.sum(mole_fractions)
        
        # Perform flash
        try: 
            res = flasher.flash(T=T_K, P=P_Pa, zs=mole_fractions.tolist())
        except Exception as e: 
            print(f"⚠️  Flash failed at P={P_bar:.2f} bar, T={T_C:.1f}°C: {e}")
            # Return fallback properties
            return self.fallback_properties(P_bar, T_C, components, mole_fractions)
        
        # Extract properties
        try:
            MW = res.MW()  # g/mol
            Z = res.Z()
            rho = res.rho_mass()  # kg/m³
            
            # Transport properties
            mu = res.mu()  # Pa·s
            Cp = res.Cp_mass()  # J/kg/K
            Cv = res.Cv_mass()  # J/kg/K
            k = res.k()  # W/m/K
            H = res.H_mass()  # J/kg
            
            # Calculate gamma
            if Cv > 0:
                gamma = Cp / Cv
            else:  
                gamma = 1.4
            
            return {
                'MW': MW,
                'Z': Z,
                'rho': rho,
                'mu': mu,
                'gamma': gamma,
                'Cp': Cp,
                'k': k,
                'H':  H,
                'P_Pa': P_Pa,
                'T_K': T_K
            }
        
        except Exception as e:
            print(f"⚠️  Property extraction failed: {e}")
            return self.fallback_properties(P_bar, T_C, components, mole_fractions)
    
    def fallback_properties(self, P_bar: float, T_C: float, 
                          components: list, mole_fractions: list) -> dict:
        """
        Fallback properties if flash fails (ideal gas approximation)
        """
        T_K = T_C + 273.15
        P_Pa = P_bar * 1e5
        
        # Molecular weight (mole-weighted average)
        from thermo.chemical import Chemical
        MW = 0.0
        for comp, zi in zip(components, mole_fractions):
            try:
                chem = Chemical(comp)
                MW += zi * chem.MW
            except:  
                MW += zi * 28.0  # Default to N2
        
        # Ideal gas
        Z = 1.0
        rho = (P_Pa * MW / 1000.0) / (Z * self.R * T_K)
        
        # Approximate transport properties
        mu = 1.8e-5  # Pa·s (typical for light gases)
        Cp = 1040.0  # J/kg/K
        gamma = 1.4
        k = 0.025  # W/m/K
        H = Cp * T_K
        
        return {
            'MW': MW,
            'Z': Z,
            'rho': rho,
            'mu': mu,
            'gamma':  gamma,
            'Cp':  Cp,
            'k':  k,
            'H': H,
            'P_Pa':  P_Pa,
            'T_K': T_K
        }
    
    def update_component_state(self, state, components:  list, mole_fractions:  list):
        """
        Update ComponentState with new gas properties
        
        Args:  
            state: ComponentState object
            components: List of component names
            mole_fractions:  Mole fractions
            
        Returns: 
            Updated ComponentState
        """
        
        # Convert from internal units (Pa, K) to calculation units (bar, °C)
        P_bar = state.pressure / 1e5
        T_C = state.temperature - 273.15
        
        # Calculate properties
        props = self.calculate_properties(P_bar, T_C, components, mole_fractions)
        
        # Update state
        state.MW = props['MW']
        state.Z = props['Z']
        state.rho = props['rho']
        state.mu = props['mu']
        state.gamma = props['gamma']
        state.Cp = props['Cp']
        state.k = props['k']
        state.H = props['H']
        
        return state


# ============================================================================
# GLOBAL INSTANCE (Singleton pattern for performance)
# ============================================================================

_gas_calculator = None

def get_gas_calculator() -> GasPropertiesCalculator:
    """Get global gas properties calculator instance"""
    global _gas_calculator
    if _gas_calculator is None:
        _gas_calculator = GasPropertiesCalculator()
    return _gas_calculator


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def calculate_gas_properties(P_bar: float, T_C: float, 
                            components: list, mole_fractions: list) -> dict:
    """
    Convenience function to calculate gas properties
    
    Usage:
        props = calculate_gas_properties(15.0, 40.0, ['Methane', 'Nitrogen'], [0.9, 0.1])
    """
    calc = get_gas_calculator()
    return calc.calculate_properties(P_bar, T_C, components, mole_fractions)