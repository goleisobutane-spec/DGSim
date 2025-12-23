"""
Volume Component (Cavity, Annulus, Vent)

Author: mgole1031
Date:  2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent. parent))

from modular.core.component import Component, ComponentState


class Volume(Component):
    """
    Generic pressure vessel/volume component
    
    Can represent:
    - Seal cavity
    - Annulus
    - Vent line
    - Buffer gas chamber
    
    Configuration:
        volume:  Volume [m³]
        composition: Gas composition dict
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        super().__init__(name, config)
        
        # Extract configuration
        self.volume = config['volume']  # m³
        
        # Gas composition
        self.components = config. get('components', ['Nitrogen'])
        self.mole_fractions = config.get('mole_fractions', [1.0])
        
        # Universal gas constant
        self.R = 8314.4621  # J/(kmol·K)
        
    def initialize(self, initial_state: ComponentState):
        """Initialize volume with given state"""
        self.state = initial_state
        
        # Calculate initial mass from ideal gas law if not provided
        if initial_state.mass is None or initial_state.mass == 0:
            self.state.mass = (
                initial_state.pressure * self.volume * initial_state.MW
            ) / (initial_state.Z * self.R * initial_state.temperature)
    
    def update_state(self, dt: float, 
                    mass_in: float, T_in: float,
                    mass_out: float) -> ComponentState:
        """
        Update volume state using mass and energy balance
        
        Args:
            dt: Time step [s]
            mass_in:  Mass flow in [kg]
            T_in:  Inlet temperature [K]
            mass_out: Mass flow out [kg]
            
        Returns: 
            Updated ComponentState
        """
        
        # Mass balance
        m_old = self.state.mass
        dm = mass_in - mass_out
        m_new = max(m_old + dm, 1e-6)  # Prevent negative mass
        
        # Energy balance (simplified mixing model)
        if mass_in > 1e-8 and self.state. Cp: 
            Q_old = m_old * self.state. Cp * self.state.temperature
            Q_in = mass_in * self.state. Cp * T_in
            Q_out = mass_out * self.state. Cp * self.state.temperature
            
            Q_new = Q_old + Q_in - Q_out
            T_new = Q_new / (m_new * self.state. Cp)
        else:
            T_new = self.state.temperature
        
        # Clip temperature to physical range
        T_new = max(min(T_new, 500.0), 200.0)
        
        # Update pressure using ideal gas law
        P_new = (m_new * self.state.Z * self.R * T_new) / (self.volume * self.state.MW)
        P_new = max(P_new, 101325.0)  # Prevent vacuum
        
        # Create updated state
        new_state = ComponentState(
            pressure=P_new,
            temperature=T_new,
            mass=m_new,
            MW=self.state.MW,
            Z=self.state.Z,
            rho=(P_new * self.state.MW / 1000.0) / (self.state.Z * self.R * T_new),
            mu=self.state.mu,
            gamma=self.state.gamma,
            Cp=self.state. Cp
        )
        
        self.state = new_state
        return new_state
    
    def get_pressure(self) -> float:
        """Get current pressure [Pa]"""
        return self.state.pressure if self.state else 0.0
    
    def get_temperature(self) -> float:
        """Get current temperature [K]"""
        return self.state.temperature if self.state else 300.0
    
    def get_mass(self) -> float:
        """Get current mass [kg]"""
        return self.state.mass if self.state else 0.0