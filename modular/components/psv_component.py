"""
PSV (Pressure Safety Valve) Component

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular.flow_functions.numba_flows import orifice_flow_numba


class PSV(Component):
    """
    Pressure Safety Valve (PSV) Component
    
    Opens at set pressure, closes at blowdown pressure. 
    Uses orifice flow when open.
    
    Configuration:
        set_pressure: Opening pressure [Pa]
        blowdown_ratio: Blowdown ratio (default 0.93)
        orifice_area: Orifice area [m²]
        back_pressure:  Discharge pressure [Pa]
        Cd: Discharge coefficient (default 0.975)
    """
    
    def __init__(self, name:  str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Extract config
        self.set_pressure = config['set_pressure']  # Pa
        self.blowdown_ratio = config.get('blowdown_ratio', 0.93)
        self.blowdown_pressure = self.set_pressure * self.blowdown_ratio
        self.orifice_area = config['orifice_area']  # m²
        self.back_pressure = config.get('back_pressure', 101325.0)  # Pa
        self.Cd = config.get('Cd', 0.975)
        
        # PSV state
        self.is_open = False
        self.last_mdot = 0.0
        
    def initialize(self, initial_state: ComponentState = None):
        """Initialize PSV as closed"""
        self.state = initial_state
        self.is_open = False
    
    def calculate_flow(self, upstream: ComponentState, downstream: ComponentState) -> float:
        """
        Calculate mass flow rate through PSV
        
        Args:
            upstream: Upstream volume state
            downstream: Downstream volume state (usually atmosphere)
            
        Returns: 
            mdot: Mass flow rate [kg/s] (positive = upstream to downstream)
        """
        
        # Check if PSV should open
        if upstream.pressure >= self.set_pressure and not self.is_open:
            self.is_open = True
        
        # Check if PSV should close
        if upstream.pressure < self.blowdown_pressure and self.is_open:
            self.is_open = False
        
        # Calculate flow if open
        if self.is_open:
            mdot = orifice_flow_numba(
                P_up_Pa=upstream.pressure,
                P_down_Pa=self.back_pressure,
                T_up_K=upstream.temperature,
                area_m2=self.orifice_area,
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
    
    def get_status(self) -> str:
        """Get PSV status string"""
        if self.is_open:
            return "OPEN"
        else: 
            return "CLOSED"
    
    def is_valve_open(self) -> bool:
        """Check if PSV is currently open"""
        return self.is_open