"""
Valve Component (PCV and BPV)

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular.flow_functions.numba_flows import NUMBA_AVAILABLE

# Import Numba valve functions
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
def pcv_flow_numba(P_up_Pa, P_set_Pa, T_up_K, Cv, MW, Z, gamma):
    """NUMBA-compiled Pressure Control Valve flow"""
    if P_up_Pa <= P_set_Pa:
        return 0.0
    
    R = 8314.4621 / MW
    rho = (P_up_Pa * MW / 1000.0) / (Z * R * T_up_K)
    delta_P = P_up_Pa - P_set_Pa
    
    PR = P_set_Pa / P_up_Pa
    PR_crit = (2.0 / (gamma + 1.0)) ** (gamma / (gamma - 1.0))
    
    if PR <= PR_crit:
        term1 = gamma * MW / 1000.0 / (R * T_up_K * Z)
        term2 = (2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))
        mdot = Cv * 1e-4 * P_up_Pa * (term1 ** 0.5) * term2
    else:
        mdot = Cv * 1e-4 * (2.0 * rho * delta_P) ** 0.5
    
    if mdot < 0:
        return 0.0
    return mdot


@njit(cache=True, fastmath=True)
def bpv_flow_numba(P_up_Pa, P_down_Pa, P_set_Pa, T_up_K, Cv, MW, Z, gamma):
    """NUMBA-compiled Back Pressure Valve flow"""
    if P_up_Pa <= P_set_Pa:
        return 0.0
    
    R = 8314.4621 / MW
    rho = (P_up_Pa * MW / 1000.0) / (Z * R * T_up_K)
    delta_P_total = P_up_Pa - P_down_Pa
    
    overpressure = P_up_Pa - P_set_Pa
    opening_range = P_set_Pa * 0.10
    valve_opening = overpressure / opening_range
    if valve_opening > 1.0:
        valve_opening = 1.0
    
    Cv_effective = Cv * valve_opening
    
    PR = P_down_Pa / P_up_Pa
    PR_crit = (2.0 / (gamma + 1.0)) ** (gamma / (gamma - 1.0))
    
    if PR <= PR_crit:
        term1 = gamma * MW / 1000.0 / (R * T_up_K * Z)
        term2 = (2.0 / (gamma + 1.0)) ** ((gamma + 1.0) / (2.0 * (gamma - 1.0)))
        mdot = Cv_effective * 1e-4 * P_up_Pa * (term1 ** 0.5) * term2
    else:
        mdot = Cv_effective * 1e-4 * (2.0 * rho * delta_P_total) ** 0.5
    
    if mdot < 0:
        return 0.0
    return mdot


class Valve(Component):
    """
    Control Valve Component
    
    Supports: 
    - PCV (Pressure Control Valve): Maintains set pressure downstream
    - BPV (Back Pressure Valve): Opens when upstream exceeds setpoint
    
    Configuration:
        valve_type: 'PCV' or 'BPV'
        Cv: Valve flow coefficient
        set_pressure: Setpoint pressure [Pa]
        flare_pressure: Downstream pressure (BPV only) [Pa]
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Extract config
        self.valve_type = config['valve_type']  # 'PCV' or 'BPV'
        self.Cv = config['Cv']
        self.set_pressure = config['set_pressure']  # Pa
        
        if self.valve_type == 'BPV':
            self.flare_pressure = config.get('flare_pressure', 101325.0)  # Pa
        
        # Last calculated flow
        self.last_mdot = 0.0
        self.valve_status = "CLOSED"
        
    def initialize(self, initial_state: ComponentState = None):
        """Valve doesn't have state - it's just a restriction"""
        self.state = initial_state
    
    def calculate_flow(self, upstream:  ComponentState, downstream: ComponentState) -> float:
        """
        Calculate mass flow rate through valve
        
        Args:
            upstream: Upstream volume state
            downstream: Downstream volume state
            
        Returns:
            mdot: Mass flow rate [kg/s] (positive = upstream to downstream)
        """
        
        if self.valve_type == 'PCV':
            # Pressure Control Valve - maintains set pressure at vent
            mdot = pcv_flow_numba(
                P_up_Pa=upstream.pressure,
                P_set_Pa=self.set_pressure,
                T_up_K=upstream.temperature,
                Cv=self.Cv,
                MW=upstream.MW,
                Z=upstream.Z,
                gamma=upstream.gamma
            )
            
            if mdot > 1e-10:
                self.valve_status = "OPEN"
            else:
                self.valve_status = "CLOSED"
        
        elif self.valve_type == 'BPV': 
            # Back Pressure Valve - opens when upstream exceeds setpoint
            mdot = bpv_flow_numba(
                P_up_Pa=upstream.pressure,
                P_down_Pa=self.flare_pressure,
                P_set_Pa=self.set_pressure,
                T_up_K=upstream.temperature,
                Cv=self.Cv,
                MW=upstream.MW,
                Z=upstream.Z,
                gamma=upstream.gamma
            )
            
            if upstream.pressure > self.set_pressure:
                opening_pct = min((upstream.pressure - self.set_pressure) / (self.set_pressure * 0.10) * 100, 100)
                self.valve_status = f"OPEN ({opening_pct:.0f}%)"
            else:
                self.valve_status = "CLOSED"
        
        else:
            mdot = 0.0
            self.valve_status = "DISABLED"
        
        self.last_mdot = mdot
        return mdot
    
    def get_flow_rate(self) -> float:
        """Get last calculated flow rate [kg/s]"""
        return self.last_mdot
    
    def get_status(self) -> str:
        """Get valve status string"""
        return self.valve_status