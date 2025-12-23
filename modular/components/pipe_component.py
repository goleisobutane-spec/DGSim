"""
Pipe Component (with friction)

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular.flow_functions.numba_flows import NUMBA_AVAILABLE

# Import or define pipe flow function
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
def pipe_flow_numba(P_up_Pa, P_down_Pa, T_up_K, diameter_m, length_m, 
                   roughness_m, MW, Z, mu, gamma):
    """NUMBA-compiled pipe flow with friction"""
    if P_up_Pa <= P_down_Pa:
        return 0.0
    
    R = 8314.4621 / MW
    PI = 3.141592653589793
    A = PI * (diameter_m / 2.0) ** 2
    rho = (P_up_Pa * MW / 1000.0) / (Z * R * T_up_K)
    delta_P = P_up_Pa - P_down_Pa
    
    if diameter_m > 0:
        L_D = length_m / diameter_m
    else:
        L_D = 0.0
    
    if L_D < 1.0:
        Cd = 0.62
    elif L_D < 2.0:
        Cd = 0.70
    else:
        Cd = 0.78
    
    if rho > 0: 
        v = (2.0 * delta_P / rho) ** 0.5
    else:
        v = 1.0
    
    for iteration in range(10):
        if mu > 0:
            Re = rho * v * diameter_m / mu
        else: 
            Re = 1e6
        
        if Re > 2300:
            if diameter_m > 0:
                e_D = roughness_m / diameter_m
            else:
                e_D = 0.0
            
            if Re > 0:
                arg = e_D / 3.7 + 5.74 / (Re ** 0.9)
                if arg > 1e-10:
                    log10_arg = 0.43429448190325176 * (arg ** (-1.0))
                    f = 0.25 / (log10_arg ** 2)
                else:
                    f = 0.02
            else:
                f = 0.02
        else:
            if Re > 0:
                f = 64.0 / Re
            else:
                f = 0.064
        
        K_entrance = (1.0 / Cd - 1.0) ** 2
        K_friction = f * L_D
        K_exit = 1.0
        K_total = K_entrance + K_friction + K_exit
        
        if K_total > 0 and rho > 0:
            v_new = (2.0 * delta_P / (rho * K_total)) ** 0.5
        else:
            v_new = 0.0
        
        if abs(v_new - v) < 0.01:
            v = v_new
            break
        
        v = 0.6 * v_new + 0.4 * v
    
    mdot = rho * A * v
    
    if mdot < 0:
        return 0.0
    return mdot


class Pipe(Component):
    """
    Pipe Component with Friction
    
    Includes:
    - Entrance/exit losses
    - Friction losses (Colebrook-White)
    - Compressibility effects
    
    Configuration:
        diameter: Inner diameter [m]
        length:  Length [m]
        roughness: Surface roughness [m] (default:  0.045e-3 for steel)
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Extract geometry
        self.diameter = config['diameter']  # m
        self.length = config['length']  # m
        self.roughness = config.get('roughness', 0.045e-3)  # m (default:  steel)
        
        # Last calculated flow
        self.last_mdot = 0.0
        
    def initialize(self, initial_state: ComponentState = None):
        """Pipe doesn't have state - it's just a restriction"""
        self.state = initial_state
    
    def calculate_flow(self, upstream: ComponentState, downstream: ComponentState) -> float:
        """
        Calculate mass flow rate through pipe
        
        Args:
            upstream: Upstream volume state
            downstream: Downstream volume state
            
        Returns: 
            mdot: Mass flow rate [kg/s] (positive = upstream to downstream)
        """
        
        # Forward flow only
        if upstream.pressure > downstream.pressure:
            mdot = pipe_flow_numba(
                P_up_Pa=upstream.pressure,
                P_down_Pa=downstream.pressure,
                T_up_K=upstream.temperature,
                diameter_m=self.diameter,
                length_m=self.length,
                roughness_m=self.roughness,
                MW=upstream.MW,
                Z=upstream.Z,
                mu=upstream.mu,
                gamma=upstream.gamma
            )
        else:
            mdot = 0.0
        
        self.last_mdot = mdot
        return mdot
    
    def get_flow_rate(self) -> float:
        """Get last calculated flow rate [kg/s]"""
        return self.last_mdot
    
    @staticmethod
    def from_diameter_length(name: str, diameter: float, length: float, roughness: float = 0.045e-3):
        """
        Convenience constructor
        
        Args:
            name: Component name
            diameter:  Diameter [m]
            length:  Length [m]
            roughness: Surface roughness [m]
        """
        return Pipe(name, {
            'diameter':  diameter,
            'length': length,
            'roughness': roughness
        })