"""
Seal Face Component - The Heart of Dry Gas Seals

Includes:
- Face geometry (inner/outer diameter, groove patterns)
- Gap calculations (static + dynamic)
- Film thickness effects
- Coning effects
- Thermal deformation
- Pressure distribution

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular.flow_functions.numba_flows import NUMBA_AVAILABLE

if NUMBA_AVAILABLE: 
    from numba import njit
else:
    def njit(*args, **kwargs):
        def decorator(func):
            return func
        if len(args) == 1 and callable(args[0]):
            return args[0]
        return decorator


@njit(cache=True, fastmath=True)
def seal_face_flow_numba(P_up_Pa, P_down_Pa, T_up_K, gap_m, diameter_m, 
                         groove_depth_m, groove_density, MW, Z, mu, gamma):
    """
    NUMBA-compiled seal face flow
    
    Includes:
    - Compressible Couette-Poiseuille flow
    - Groove effects (enhanced flow)
    - Choked flow detection
    """
    if P_up_Pa <= P_down_Pa or gap_m <= 0:
        return 0.0
    
    R = 8314.4621 / MW
    PI = 3.141592653589793
    
    # Flow area (annular seal face)
    A_seal = PI * diameter_m * gap_m
    
    # Effective area with groove enhancement
    groove_factor = 1.0 + groove_depth_m / gap_m * groove_density
    A_eff = A_seal * groove_factor
    
    # Upstream density
    rho1 = (P_up_Pa * MW / 1000.0) / (Z * R * T_up_K)
    
    # Pressure ratio
    PR = P_down_Pa / P_up_Pa
    PR_crit = (2.0 / (gamma + 1.0)) ** (gamma / (gamma - 1.0))
    
    # Discharge coefficient (depends on gap/diameter ratio)
    if diameter_m > 0:
        gap_ratio = gap_m / diameter_m
    else:
        gap_ratio = 0.0001
    
    if gap_ratio < 0.0001:
        Cd = 0.65  # Very tight seal
    elif gap_ratio < 0.001:
        Cd = 0.70
    else:
        Cd = 0.75
    
    # Choked flow
    if PR <= PR_crit:
        term1 = gamma * MW / 1000.0 / (R * T_up_K * Z)
        term2 = (2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))
        mdot = Cd * A_eff * P_up_Pa * (term1 ** 0.5) * term2
    else:
        # Subsonic flow
        delta_P = P_up_Pa - P_down_Pa
        mdot = Cd * A_eff * (2.0 * rho1 * delta_P) ** 0.5
    
    if mdot < 0:
        return 0.0
    return mdot


class SealFace(Component):
    """
    Seal Face Component - The Main Seal
    
    Configuration:
        # Geometry
        inner_diameter:  Inner diameter (ID) [m]
        outer_diameter:  Outer diameter (OD) [m]
        
        # Gap
        static_gap: Static gap (unmounted) [m]
        dynamic_gap: Running gap (with pressure/thermal) [m]
        
        # Grooves (if any)
        groove_pattern: 'spiral', 'radial', 'twave', 'none'
        groove_depth:  Groove depth [m]
        groove_density: Groove coverage (0-1)
        num_grooves: Number of grooves
        
        # Operating Conditions
        pressure_balance_ratio: Balance ratio (typ 0.70-0.85)
        coning_factor: Thermal coning effect [m/°C]
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # === GEOMETRY ===
        self.inner_diameter = config.get('inner_diameter', 0.100)  # m (100mm default)
        self.outer_diameter = config.get('outer_diameter', 0.150)  # m (150mm default)
        
        # Mean diameter for flow calculations
        self.mean_diameter = (self.inner_diameter + self.outer_diameter) / 2.0
        
        # === GAP ===
        self.static_gap = config.get('static_gap', 3e-6)  # m (3 microns default)
        self.dynamic_gap = config.get('dynamic_gap', 3e-6)  # m
        
        # === GROOVES ===
        self.groove_pattern = config.get('groove_pattern', 'spiral')
        self.groove_depth = config.get('groove_depth', 10e-6)  # m (10 microns)
        self.groove_density = config.get('groove_density', 0.30)  # 30% coverage
        self.num_grooves = config.get('num_grooves', 12)
        
        # === OPERATING ===
        self.balance_ratio = config.get('pressure_balance_ratio', 0.75)
        self.coning_factor = config.get('coning_factor', 0.1e-6)  # m/°C
        
        # === STATE ===
        self.last_mdot = 0.0
        self.film_thickness = self.dynamic_gap
        self.face_temperature = 300.0  # K
        
    def initialize(self, initial_state: ComponentState = None):
        """Initialize seal face"""
        self.state = initial_state
    
    def calculate_flow(self, upstream:  ComponentState, downstream: ComponentState) -> float:
        """
        Calculate leakage flow across seal face
        
        Args: 
            upstream: High pressure side (seal cavity)
            downstream: Low pressure side (annulus)
            
        Returns: 
            mdot: Mass flow rate [kg/s]
        """
        
        # Update film thickness based on pressure/temperature
        self.update_film_thickness(upstream.pressure, downstream.pressure, upstream.temperature)
        
        # Calculate flow
        mdot = seal_face_flow_numba(
            P_up_Pa=upstream.pressure,
            P_down_Pa=downstream.pressure,
            T_up_K=upstream.temperature,
            gap_m=self.film_thickness,
            diameter_m=self.mean_diameter,
            groove_depth_m=self.groove_depth,
            groove_density=self.groove_density,
            MW=upstream.MW,
            Z=upstream.Z,
            mu=upstream.mu,
            gamma=upstream.gamma
        )
        
        self.last_mdot = mdot
        return mdot
    
    def update_film_thickness(self, P_high: float, P_low: float, T:  float):
        """
        Update film thickness based on operating conditions
        
        Accounts for:
        - Pressure closing force
        - Thermal coning (opens gap)
        - Centrifugal opening (if rotating)
        """
        
        # Base gap
        h = self.dynamic_gap
        
        # Thermal coning effect (hotter → gap opens)
        delta_T = T - 300.0  # Relative to 300K baseline
        h_thermal = self.coning_factor * delta_T
        
        # Pressure closing effect (simplified)
        delta_P = P_high - P_low
        if delta_P > 0:
            # Closing force reduces gap (very simplified!)
            closing_factor = 1.0 - (delta_P / 5e6) * 0.1  # 10% reduction at 50 bar
            closing_factor = max(closing_factor, 0.5)  # Don't close more than 50%
        else:
            closing_factor = 1.0
        
        # Combined effect
        h_effective = h * closing_factor + h_thermal
        
        # Physical limits
        h_effective = max(h_effective, 0.5e-6)  # Min 0.5 microns
        h_effective = min(h_effective, 20e-6)   # Max 20 microns
        
        self.film_thickness = h_effective
        self.face_temperature = T
    
    def get_flow_rate(self) -> float:
        """Get last calculated flow rate [kg/s]"""
        return self.last_mdot
    
    def get_film_thickness(self) -> float:
        """Get current film thickness [m]"""
        return self.film_thickness
    
    def get_film_thickness_microns(self) -> float:
        """Get current film thickness [microns]"""
        return self.film_thickness * 1e6
    
    def get_face_area(self) -> float:
        """Get seal face area [m²]"""
        return np.pi * (self.outer_diameter**2 - self.inner_diameter**2) / 4.0
    
    def get_mean_velocity(self) -> float:
        """Get mean gas velocity in film [m/s]"""
        if self.film_thickness > 0 and self.last_mdot > 0:
            # Simplified - assumes uniform density
            A = np.pi * self.mean_diameter * self.film_thickness
            rho = 10.0  # Rough estimate kg/m³
            v = self.last_mdot / (rho * A)
            return v
        return 0.0
    
    def get_status_string(self) -> str:
        """Get status for display"""
        return (
            f"Gap: {self.get_film_thickness_microns():.2f} μm | "
            f"Flow: {self.last_mdot*1000:.4f} g/s | "
            f"T_face: {self.face_temperature-273.15:.1f}°C"
        )