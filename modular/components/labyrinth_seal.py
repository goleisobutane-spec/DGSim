"""
Labyrinth Seal Component

Wraps the Numba-compiled labyrinth flow function.

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

# Add parent directory to path to import modular package
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular.flow_functions.numba_flows import labyrinth_flow_numba


class Labyrinth(Component):
    """
    Labyrinth seal component
    
    Configuration:
        shaft_od: Shaft outer diameter [m]
        radial_clearance: Radial clearance [m]
        length:  Axial length [m]
        num_teeth: Number of teeth
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Extract geometry
        self.shaft_od = config['shaft_od']  # meters
        self.radial_clearance = config['radial_clearance']  # meters
        self.length = config['length']  # meters
        self.num_teeth = config['num_teeth']
        
        # Last calculated flow
        self.last_mdot = 0.0
        
    def initialize(self, initial_state: ComponentState = None):
        """Labyrinth doesn't have state - it's just a restriction"""
        self.state = initial_state  # Can be None
    
    def calculate_flow(self, upstream:  ComponentState, downstream: ComponentState) -> float:
        """
        Calculate mass flow rate through labyrinth seal
        
        Args:
            upstream: Upstream volume state
            downstream: Downstream volume state
            
        Returns:
            mdot: Mass flow rate [kg/s] (positive = upstream to downstream)
        """
        
        # Handle bidirectional flow
        if upstream.pressure > downstream.pressure:
            # Forward flow
            mdot = labyrinth_flow_numba(
                P_up_Pa=upstream.pressure,
                P_down_Pa=downstream.pressure,
                T_up_K=upstream.temperature,
                shaftod_m=self.shaft_od,
                radclr_m=self.radial_clearance,
                length_m=self.length,
                nteeth=self.num_teeth,
                MW=upstream.MW,
                Z=upstream.Z,
                mu=upstream.mu,
                gamma=upstream.gamma
            )
        else:
            # Reverse flow
            mdot = -labyrinth_flow_numba(
                P_up_Pa=downstream.pressure,
                P_down_Pa=upstream.pressure,
                T_up_K=downstream.temperature,
                shaftod_m=self.shaft_od,
                radclr_m=self.radial_clearance,
                length_m=self.length,
                nteeth=self.num_teeth,
                MW=downstream.MW,
                Z=downstream.Z,
                mu=downstream.mu,
                gamma=downstream.gamma
            )
        
        self.last_mdot = mdot
        return mdot
    
    def get_flow_rate(self) -> float:
        """Get last calculated flow rate [kg/s]"""
        return self.last_mdot