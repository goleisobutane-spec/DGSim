"""
Base Component Class for Modular Seal Simulator

Units:
- Pressure: Pa (internally), bar (display)
- Temperature: K (internally), °C (display)
- Flow: kg/s

Author: mgole1031 + Copilot
Date: 2025-12-23
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, Optional


@dataclass
class ComponentState:  
    """
    State variables for any component
    
    Internal Units:
    - pressure: Pa
    - temperature: K
    - mass: kg (for volumes only)
    """
    pressure:  float  # Pa
    temperature: float  # K
    mass: Optional[float] = None  # kg (for volumes only)
    
    # Gas properties (cached for performance)
    MW: float = 28.0  # Molecular weight [g/mol]
    Z: float = 1.0    # Compressibility factor
    rho: Optional[float] = None  # Density [kg/m³]
    mu: float = 1.8e-5  # Viscosity [Pa·s]
    gamma: float = 1.4  # Specific heat ratio
    Cp: float = 1040.0  # Specific heat [J/kg/K]
    
    # Optional transport properties
    k:  float = 0.025  # Thermal conductivity [W/m/K]
    H: float = 0.0    # Enthalpy [J/kg]
    
    # Composition (for volumes)
    components: list = field(default_factory=lambda: ['Nitrogen'])
    mole_fractions: list = field(default_factory=lambda: [1.0])
    
    def __post_init__(self):
        """Validate state"""
        assert self.pressure > 0, f"Pressure must be positive, got {self.pressure}"
        assert self.temperature > 0, f"Temperature must be positive, got {self.temperature}"
    
    # ========================================================================
    # UNIT CONVERSION HELPERS
    # ========================================================================
    
    @property
    def pressure_bar(self) -> float:
        """Get pressure in bar"""
        return self.pressure / 1e5
    
    @pressure_bar.setter
    def pressure_bar(self, value: float):
        """Set pressure from bar"""
        self.pressure = value * 1e5
    
    @property
    def temperature_C(self) -> float:
        """Get temperature in °C"""
        return self.temperature - 273.15
    
    @temperature_C.setter
    def temperature_C(self, value: float):
        """Set temperature from °C"""
        self.temperature = value + 273.15
    
    @classmethod
    def from_bar_C(cls, P_bar: float, T_C: float, **kwargs):
        """
        Create ComponentState from bar and °C
        
        Usage:
            state = ComponentState.from_bar_C(15.0, 40.0)
        """
        return cls(
            pressure=P_bar * 1e5,
            temperature=T_C + 273.15,
            **kwargs
        )


class Component(ABC):
    """
    Abstract base class for all physical components
    
    Each component can:   
    - Hold state (pressure, temperature, mass for volumes)
    - Calculate flow rates to/from other components  
    - Update its state based on mass/energy balance
    """
    
    def __init__(self, name: str, config: Dict[str, Any]):
        self.name = name
        self.config = config
        self.state: Optional[ComponentState] = None
        
    @abstractmethod
    def initialize(self, initial_state: ComponentState):
        """Initialize component state"""
        pass
    
    def get_state(self) -> ComponentState:
        """Get current component state"""
        return self.state
    
    def __repr__(self):
        return f"{self.__class__.__name__}(name='{self.name}')"