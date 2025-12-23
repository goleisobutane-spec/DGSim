"""
Volume Component (Cavity, Annulus, Vent)

Author: mgole1031
Date:  2025-12-22
"""

from typing import Dict, Any
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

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
        self.components = config.get('components', ['Nitrogen'])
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

    def update_state(self, dt:  float, mass_in: float, T_in: float, mass_out: float):
        """
        Update volume state with mass/energy balance
        
        Args:
            dt: Time step [s]
            mass_in:  Mass added [kg]
            T_in:  Inlet temperature [K]
            mass_out: Mass removed [kg]
        """
        if self.state is None:
            return
        
        # Update mass
        self.state.mass += (mass_in - mass_out)
        
        # Prevent negative mass
        if self.state.mass < 1e-10:
            self.state.mass = 1e-10
        
        # Update temperature (energy balance - simplified)
        if mass_in > 1e-10:
            # Mix inlet and existing gas
            total_mass = self.state.mass
            existing_mass = total_mass - mass_in + mass_out
            
            if existing_mass > 1e-10:
                # Weighted average temperature
                self.state.temperature = (existing_mass * self.state.temperature + mass_in * T_in) / total_mass
            else:
                self.state.temperature = T_in
        
        # === CRITICAL:   Update pressure from ideal gas law ===
        # PV = nRT  →  P = (m/MW) * R * T / V
        # P = (mass * R_universal * T) / (MW * volume)
        
        R_universal = 8.314  # J/(mol·K)
        
        self.state.pressure = (self.state.mass * R_universal * self.state.temperature) / (self.state.MW * self.volume)
        
        # Update density
        self.state.rho = self.state.mass / self.volume

    def get_pressure(self) -> float:
        """Get current pressure [Pa]"""
        return self.state.pressure if self.state else 0.0
    
    def get_temperature(self) -> float:
        """Get current temperature [K]"""
        return self.state.temperature if self.state else 300.0
    
    def get_mass(self) -> float:
        """Get current mass [kg]"""
        return self.state.mass if self.state else 0.0