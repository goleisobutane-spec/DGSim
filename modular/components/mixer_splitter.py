"""
Mixer Component - Combines Multiple Inlet Streams

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, Any, List
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState


class Mixer(Component):
    """
    Mixer Component - Combines multiple inlet streams
    
    Physical behavior:
    - Mass balance:   mdot_out = sum(mdot_in)
    - Energy balance: Mixed temperature based on mass-weighted average
    - Pressure:  Minimum of inlet pressures (or user-specified)
    
    Configuration:
        num_inlets: Number of inlet ports
        pressure_drop: Optional pressure drop [Pa]
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        self.num_inlets = config.get('num_inlets', 2)
        self.pressure_drop = config.get('pressure_drop', 0.0)  # Pa
        
        # Storage for inlet states
        self.inlet_states: List[ComponentState] = []
        self.inlet_flows: List[float] = []
        
    def initialize(self, initial_state: ComponentState = None):
        """Mixer doesn't have state - it's a junction"""
        self.state = initial_state
    
    def calculate_mixed_state(self, inlet_states: List[ComponentState], 
                             inlet_flows: List[float]) -> ComponentState:
        """
        Calculate outlet state from mixed inlets
        
        Args: 
            inlet_states: List of inlet ComponentStates
            inlet_flows: List of mass flow rates [kg/s]
            
        Returns:
            Mixed outlet ComponentState
        """
        
        # Store for later
        self.inlet_states = inlet_states
        self.inlet_flows = inlet_flows
        
        # Total flow
        total_flow = sum(inlet_flows)
        
        if total_flow < 1e-10:
            # No flow - return first inlet state
            return inlet_states[0] if inlet_states else ComponentState(
                pressure=101325.0, temperature=300.0
            )
        
        # Mass-weighted average temperature
        T_mixed = sum(f * s.temperature for f, s in zip(inlet_flows, inlet_states)) / total_flow
        
        # Pressure - minimum of inlets (or apply pressure drop)
        P_min = min(s.pressure for s in inlet_states)
        P_out = P_min - self.pressure_drop
        P_out = max(P_out, 101325.0)  # Can't go below atmospheric
        
        # Use properties from dominant inlet (highest flow)
        dominant_idx = inlet_flows.index(max(inlet_flows))
        dominant = inlet_states[dominant_idx]
        
        # Create mixed state
        mixed_state = ComponentState(
            pressure=P_out,
            temperature=T_mixed,
            MW=dominant.MW,  # Simplified - should mix compositions
            Z=dominant.Z,
            mu=dominant.mu,
            gamma=dominant.gamma,
            Cp=dominant.Cp
        )
        
        return mixed_state
    
    def get_total_inlet_flow(self) -> float:
        """Get total inlet flow rate"""
        return sum(self.inlet_flows)


class Splitter(Component):
    """
    Splitter Component - Splits one inlet into multiple outlets
    
    Physical behavior:
    - Mass balance:  sum(mdot_out) = mdot_in
    - All outlets have same state as inlet
    - Flow split based on downstream pressures (resistance-based)
    
    Configuration: 
        num_outlets: Number of outlet ports
        split_ratios: Optional fixed split ratios (list, sums to 1.0)
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        self.num_outlets = config.get('num_outlets', 2)
        self.split_ratios = config.get('split_ratios', None)  # None = auto-split
        
        # Storage
        self.inlet_state: ComponentState = None
        self.inlet_flow:  float = 0.0
        self.outlet_flows: List[float] = [0.0] * self.num_outlets
        
    def initialize(self, initial_state: ComponentState = None):
        """Splitter doesn't have state"""
        self.state = initial_state
    
    def calculate_split_flows(self, inlet_state: ComponentState, 
                             inlet_flow: float,
                             outlet_pressures: List[float]) -> List[float]:
        """
        Calculate outlet flows based on split ratios or pressures
        
        Args: 
            inlet_state:  Inlet ComponentState
            inlet_flow:  Inlet mass flow rate [kg/s]
            outlet_pressures: List of downstream pressures [Pa]
            
        Returns:
            List of outlet mass flow rates [kg/s]
        """
        
        self.inlet_state = inlet_state
        self.inlet_flow = inlet_flow
        
        if self.split_ratios is not None:
            # Fixed split ratios
            outlet_flows = [inlet_flow * ratio for ratio in self.split_ratios]
        else:
            # Pressure-based split (higher delta-P gets more flow)
            delta_Ps = [max(inlet_state.pressure - P_out, 0.0) for P_out in outlet_pressures]
            total_delta_P = sum(delta_Ps)
            
            if total_delta_P > 0:
                outlet_flows = [inlet_flow * (dP / total_delta_P) for dP in delta_Ps]
            else:
                # Equal split if no pressure difference
                outlet_flows = [inlet_flow / self.num_outlets] * self.num_outlets
        
        self.outlet_flows = outlet_flows
        return outlet_flows
    
    def get_outlet_state(self) -> ComponentState:
        """Get outlet state (same as inlet for splitter)"""
        return self.inlet_state