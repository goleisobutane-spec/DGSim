"""
Orifice Component (Inlet, Vent, Seal Face)

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular.flow_functions.numba_flows import orifice_flow_numba


class Orifice(Component):
    """
    Orifice component (compressible flow)
    
    Can represent:
    - Inlet ports.
    - Vent orifices
    - Seal face leakage (as equivalent orifice)
    
    Configuration:
        area: Flow area [m²]
        discharge_coeff: Discharge coefficient (Cd)
    """
    
    def __init__(self, name:  str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Handle diameter (in mm) or area (in m²)
        if 'area' in config:
            self.area = config['area']  # m²
        elif 'diameter' in config: 
            # Convert diameter from mm to m, then to area
            import math
            diameter_mm = config['diameter']
            diameter_m = diameter_mm / 1000.0  # mm → m
            self.area = math.pi * (diameter_m / 2.0) ** 2
        else:  
            # Default:  5mm diameter
            import math
            self.area = math.pi * (0.005 / 2.0) ** 2
        
        self.Cd = config.get('discharge_coeff', config.get('Cd', 0.62))
        self.last_mdot = 0.0
        
    def initialize(self, initial_state:  ComponentState = None):
        """Orifice doesn't have state - it's just a restriction"""
        self.state = initial_state  # Can be None
    
    def calculate_flow(self, upstream: ComponentState, downstream: ComponentState) -> float:
        """
        Calculate mass flow rate through orifice
        
        Args: 
            upstream: Upstream volume state
            downstream: Downstream volume state
            
        Returns: 
            mdot:  Mass flow rate [kg/s] (positive = upstream to downstream)
        """
        
        # Forward flow only (orifices don't typically reverse)
        if upstream.pressure > downstream.pressure:
            mdot = orifice_flow_numba(
                P_up_Pa=upstream.pressure,
                P_down_Pa=downstream.pressure,
                T_up_K=upstream.temperature,
                area_m2=self.area,
                MW=upstream.MW,
                gamma=upstream.gamma,
                Z=upstream.Z,
                Cd=self.Cd
            )
        else:
            mdot = 0.0
        
        self.last_mdot = mdot
        return mdot
    
    def get_flow_rate(self) -> float:
        """Get last calculated flow rate [kg/s]"""
        return self.last_mdot
    
    @staticmethod
    def from_diameter(name: str, diameter: float, Cd: float = 0.62):
        """
        Convenience constructor from diameter
        
        Args: 
            name: Component name
            diameter: Orifice diameter [m]
            Cd: Discharge coefficient
            
        Returns:
            Orifice component
        """
        import math
        area = math.pi * (diameter / 2.0) ** 2
        return Orifice(name, {'area':  area, 'discharge_coeff': Cd})