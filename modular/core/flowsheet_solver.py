"""
Flowsheet Solver - Topology Analysis and Time-Stepping
PRODUCTION VERSION with automatic flow detection

Handles:
- Execution order (topological sort)
- Recycle stream detection
- Time-stepping with mass/energy balance
- Gas property updates (with fidelity control)
- Automatic flow restriction detection

Author: mgole1031
Date: 2025-12-23
"""

import numpy as np
from typing import List, Dict, Tuple, Any, Optional
from collections import defaultdict, deque
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component_base import Component, ComponentState
from modular.core.gas_properties import get_gas_calculator


class StreamConnection:
    """Represents a connection between two components"""
    
    def __init__(self, stream_name: str, from_comp: str, to_comp: str,
                 restriction_comp: Optional[Component] = None):
        self.stream_name = stream_name
        self.from_comp = from_comp
        self.to_comp = to_comp
        self.restriction_comp = restriction_comp
        self.last_mdot = 0.0
        self.upstream_state = None
        self.downstream_state = None


class FlowsheetSolver: 
    """
    Complete flowsheet solver with automatic flow detection
    """
    
    def __init__(self, components: List[Dict], streams: List[Dict], 
                 component_graph:  Dict = None):
        """
        Initialize solver
        
        Args:
            components: List of component dicts from GUI
            streams:  List of stream dicts (with execution order)
            component_graph:  Optional graph showing component connections
        """
        self.components = components
        self.streams = streams
        self.component_graph = component_graph or {}
        
        # Build component map
        self.component_map = {c['name']: c for c in components}
        
        # Gas calculator
        self.gas_calc = get_gas_calculator()
        
        # Component instances (will be created during initialization)
        self.component_instances = {}
        
        # Stream connections (enhanced)
        self.stream_connections: List[StreamConnection] = []
        
        # Volume components (for state updates)
        self.volume_components = []
        
    def validate_flowsheet(self) -> Tuple[bool, List[str]]:
        """Validate flowsheet structure"""
        errors = []
        
        # Check all stream endpoints exist
        for stream in self.streams:
            if stream['from'] not in self.component_map:
                errors.append(f"Stream '{stream['name']}':  Source '{stream['from']}' not found")
            if stream['to'] not in self.component_map:
                errors.append(f"Stream '{stream['name']}': Destination '{stream['to']}' not found")
        
        # Check boundary conditions have composition
        for comp in self.components:
            if comp['type'] == 'BoundaryCondition':
                if 'composition' not in comp['config'] or not comp['config']['composition']['components']: 
                    errors.append(f"Boundary condition '{comp['name']}' missing gas composition")
        
        # Check volumes have volume specified
        for comp in self.components:
            if comp['type'] == 'Volume':
                if 'volume' not in comp['config']:
                    errors.append(f"Volume '{comp['name']}' missing volume specification")
        
        is_valid = len(errors) == 0
        return is_valid, errors
    
    def initialize_components(self):
        """Create component instances and initialize states"""
        from modular.components.volume_component import Volume
        from modular.components.orifice_component import Orifice
        from modular.components.labyrinth_seal import Labyrinth
        from modular.components.seal_face_component import SealFace
        from modular.components.pipe_component import Pipe
        from modular.components.valve_component import Valve
        from modular.components.psv_component import PSV
        from modular.components.mixer_splitter import Mixer, Splitter
        
        component_classes = {
            'Volume': Volume,
            'Orifice':  Orifice,
            'Labyrinth': Labyrinth,
            'SealFace': SealFace,
            'Pipe': Pipe,
            'Valve':  Valve,
            'PSV': PSV,
            'Mixer': Mixer,
            'Splitter': Splitter,
        }
        
        print("\n" + "="*60)
        print("INITIALIZING COMPONENTS")
        print("="*60)
        
        for comp_data in self.components:
            comp_type = comp_data['type']
            comp_name = comp_data['name']
            config = comp_data.get('config', {})
            
            # Create instance
            if comp_type in component_classes: 
                instance = component_classes[comp_type](comp_name, config)
            elif comp_type == 'BoundaryCondition':
                # Boundary conditions are volumes with fixed state
                instance = Volume(comp_name, {'volume': 1e-3, 'is_boundary': True})
            else:
                print(f"⚠️ Unknown component type: {comp_type}")
                continue
            
            # Initialize state
            if comp_type == 'BoundaryCondition':
                # Get initial conditions (IN DISPLAY UNITS)
                P_bar = config.get('pressure', 15.0)  # bar
                T_C = config.get('temperature', 40.0)  # °C
                composition = config.get('composition', {})
                
                components = composition.get('components', ['Nitrogen'])
                mole_fractions = composition.get('mole_fractions', [1.0])
                
                # Calculate properties (gas_calc expects bar and °C) 
                props = self.gas_calc.calculate_properties(P_bar, T_C, components, mole_fractions)
                
                initial_state = ComponentState.from_bar_C(
                    P_bar=P_bar,  # ← from_bar_C converts to Pa internally
                    T_C=T_C,      # ← from_bar_C converts to K internally
                    MW=props['MW'],
                    Z=props['Z'],
                    rho=props['rho'],
                    mu=props['mu'],
                    gamma=props['gamma'],
                    Cp=props['Cp'],
                    k=props['k'],
                    H=props['H'],
                    components=components,
                    mole_fractions=mole_fractions
                )
                
                instance.initialize(initial_state)
                instance.is_boundary = True
                print(f"DEBUG: P_bar={P_bar} (type={type(P_bar)})")
                print(f"DEBUG: T_C={T_C} (type={type(T_C)})")
                print(f"DEBUG: MW={props['MW']} (type={type(props['MW'])})")
                
                print(f"✅ {comp_name} (BC): P={P_bar:.2f} bar, T={T_C:.1f}°C, MW={props['MW']:.2f}")

            elif comp_type == 'Volume':
                # Initialize volume with atmospheric conditions
                P_bar = 1.013
                T_C = 25.0
                
                components = ['Nitrogen', 'Oxygen']
                mole_fractions = [0.79, 0.21]
                
                config['components'] = components
                config['mole_fractions'] = mole_fractions
                
                props = self.gas_calc.calculate_properties(P_bar, T_C, components, mole_fractions)
                
                # Get volume IN LITERS and convert to m³
                volume_L = config.get('volume', 1.0)  # L
                volume_m3 = volume_L / 1000.0  # Convert to m³
                
                initial_mass = props['rho'] * volume_m3
                
                initial_state = ComponentState.from_bar_C(
                    P_bar=P_bar,
                    T_C=T_C,
                    MW=props['MW'],
                    Z=props['Z'],
                    rho=props['rho'],
                    mu=props['mu'],
                    gamma=props['gamma'],
                    Cp=props['Cp'],
                    k=props['k'],
                    H=props['H'],
                    components=components,
                    mole_fractions=mole_fractions,
                    mass=initial_mass
                )
                
                instance.initialize(initial_state)
                instance.is_boundary = False
                self.volume_components.append(comp_name)
                
                print(f"✅ {comp_name} (Volume): V={volume_L:.1f} L, m={initial_mass*1000:.2f} g")
            
            else: 
                # Flow restrictions don't need state
                instance.initialize(None)
                print(f"✅ {comp_name} ({comp_type}): Flow restriction")
            
            self.component_instances[comp_name] = instance
        
        print(f"\n✅ Initialized {len(self.component_instances)} components")
        print(f"   - Volumes: {len(self.volume_components)}")
        print(f"   - Restrictions: {len(self.component_instances) - len(self.volume_components)}")
    
    def build_stream_connections(self):
        """
        Build enhanced stream connections with automatic flow restriction detection
        """
        print("\n" + "="*60)
        print("BUILDING STREAM CONNECTIONS")
        print("="*60)
        
        for stream in self.streams:
            stream_name = stream['name']
            from_comp_name = stream['from']
            to_comp_name = stream['to']
            from_type = stream.get('from_type', 'Unknown')
            to_type = stream.get('to_type', 'Unknown')
            
            # Detect flow restriction component
            restriction_comp = self.detect_flow_restriction(
                from_comp_name, to_comp_name, from_type, to_type
            )
            
            conn = StreamConnection(
                stream_name=stream_name,
                from_comp=from_comp_name,
                to_comp=to_comp_name,
                restriction_comp=restriction_comp
            )
            
            self.stream_connections.append(conn)
            
            if restriction_comp:
                print(f"✅ {stream_name}:  {from_comp_name} → [{restriction_comp.name}] → {to_comp_name}")
            else:
                print(f"⚠️ {stream_name}: {from_comp_name} → [DIRECT] → {to_comp_name}")
        
        print(f"\n✅ Built {len(self.stream_connections)} stream connections")
    
    def detect_flow_restriction(self, from_comp:  str, to_comp: str, 
                            from_type: str, to_type: str) -> Optional[Component]:
        """Automatically detect which component restricts flow"""
        
        print(f"  DEBUG: Detecting restriction for {from_comp} ({from_type}) → {to_comp} ({to_type})")
        
        # Check if 'from' component is a restriction
        from_instance = self.component_instances.get(from_comp)
        if from_instance and self.is_flow_restriction(from_type):
            print(f"    → Found restriction at FROM: {from_comp}")
            return from_instance
        
        # Check if 'to' component is a restriction
        to_instance = self.component_instances.get(to_comp)
        if to_instance and self.is_flow_restriction(to_type):
            print(f"    → Found restriction at TO: {to_comp}")
            return to_instance
        
        print(f"    → No restriction found, using simple model")
        return None

    def is_flow_restriction(self, comp_type: str) -> bool:
        """Check if component type is a flow restriction"""
        return comp_type in [
            'Orifice', 'Labyrinth', 'SealFace', 'Pipe', 
            'Valve', 'PSV', 'Mixer', 'Splitter'
        ]

    def calculate_stream_flow(self, conn:  StreamConnection) -> float:
        """Calculate mass flow rate for a stream connection"""
        
        print(f"\n💧 ENTERED calculate_stream_flow for {conn.stream_name}")
        
        try:
            from_comp = self.component_instances[conn.from_comp]
            to_comp = self.component_instances[conn.to_comp]
            
            # === FIX: If from/to is a restriction, find the actual volumes ===
            actual_upstream = from_comp
            actual_downstream = to_comp
            restriction = None
            
            # If 'from' is a restriction, upstream is the component BEFORE it
            if from_comp.state is None:  # It's a restriction
                restriction = from_comp
                # Find upstream volume (look backwards in connections)
                for other_conn in self.stream_connections:
                    if other_conn.to_comp == conn.from_comp:
                        actual_upstream = self.component_instances[other_conn.from_comp]
                        break
            
            # If 'to' is a restriction, downstream is the component AFTER it
            if to_comp.state is None:  # It's a restriction
                restriction = to_comp
                # Find downstream volume (look forwards in connections)
                for other_conn in self.stream_connections:
                    if other_conn.from_comp == conn.to_comp:
                        actual_downstream = self.component_instances[other_conn.to_comp]
                        break
            
            upstream_state = actual_upstream.state
            downstream_state = actual_downstream.state
            
            print(f"   Actual upstream: {actual_upstream.name}")
            print(f"   Actual downstream: {actual_downstream.name}")
            print(f"   Restriction: {restriction.name if restriction else None}")
            
            if upstream_state is None:  
                print(f"   ❌ Upstream state is None!")
                return 0.0
            
            if downstream_state is None:  
                print(f"   ❌ Downstream state is None!")
                return 0.0
            
            # Store states
            conn.upstream_state = upstream_state
            conn.downstream_state = downstream_state
            
            P_up = upstream_state.pressure / 1e5
            P_down = downstream_state.pressure / 1e5
            
            print(f"   Upstream P: {P_up:.2f} bar")
            print(f"   Downstream P: {P_down:.2f} bar")
            print(f"   ΔP: {P_up - P_down:.2f} bar")
            
            # Use restriction if found, otherwise use conn.restriction_comp
            if restriction:
                print(f"   Using restriction: {restriction.name}")
                mdot = restriction.calculate_flow(upstream_state, downstream_state)
            elif conn.restriction_comp:
                print(f"   Using conn restriction: {conn.restriction_comp.name}")
                mdot = conn.restriction_comp.calculate_flow(upstream_state, downstream_state)
            else:
                print(f"   Using simple flow model")
                mdot = self.simple_flow_model(upstream_state, downstream_state)
            
            print(f"   ✅ Flow: {mdot*1000:.6f} g/s")
            return mdot
                
        except Exception as e:  
            print(f"   ❌ EXCEPTION:  {e}")
            import traceback
            traceback.print_exc()
            return 0.0

    def simple_flow_model(self, upstream:  ComponentState, downstream: ComponentState) -> float:
        """
        Simple pressure-driven flow model (for direct connections)
        Uses orifice equation with assumed area
        """
        delta_P = upstream.pressure - downstream.pressure
        
        if delta_P <= 0:
            return 0.0
        
        # Assume small orifice (1 mm diameter)
        area = np.pi * (0.001 / 2) ** 2  # m²
        Cd = 0.62
        
        # Simplified orifice flow
        rho = upstream.rho if upstream.rho else 10.0
        mdot = Cd * area * np.sqrt(2.0 * rho * delta_P)
        
        return mdot
    
    def update_gas_properties(self, component_name: str):
        """Update gas properties for a component"""
        comp = self.component_instances[component_name]
        
        if comp.state is not None and hasattr(comp.state, 'components'):
            self.gas_calc.update_component_state(
                comp.state,
                comp.state.components,
                comp.state.mole_fractions
            )

    def time_step(self, dt: float, fidelity_steps: int, current_step: int):
        """
        Perform one time step with REAL physics
        
        Args:
            dt: Time step [s]
            fidelity_steps: Update properties every N steps
            current_step: Current step number
        """
        
        # === STEP 1: Update gas properties (based on fidelity) ===
        if current_step % fidelity_steps == 0:
            for comp_name in self.volume_components:
                self.update_gas_properties(comp_name)
        
        # === STEP 2: Calculate flows in execution order ===
        for conn in self.stream_connections:
            mdot = self.calculate_stream_flow(conn)  # ← THIS CALLS THE FLOW CALC!
            conn.last_mdot = mdot
        print(f"\n🔄 STEP 2: Calculating flows (step {current_step})")
        print(f"   Number of connections: {len(self.stream_connections)}")

        for i, conn in enumerate(self.stream_connections):
            print(f"\n   Connection {i+1}/{len(self.stream_connections)}: {conn.stream_name}")
            mdot = self.calculate_stream_flow(conn)  
            conn.last_mdot = mdot
            print(f"   Stored mdot: {mdot*1000:.6f} g/s")
        
        # === STEP 3: Update volumes (mass & energy balance) ===
        for comp_name in self.volume_components:
            comp = self.component_instances[comp_name]
            
            # Skip boundary conditions (they stay constant)
            if hasattr(comp, 'is_boundary') and comp.is_boundary:
                continue
            
            # Calculate net mass in/out
            mass_in = 0.0
            enthalpy_in = 0.0
            mass_out = 0.0
            
            for conn in self.stream_connections:
                if conn.to_comp == comp_name:  
                    # Flow INTO this volume
                    dm = conn.last_mdot * dt
                    mass_in += dm
                    
                    # Enthalpy contribution
                    if conn.upstream_state:  
                        enthalpy_in += dm * conn.upstream_state.H
                
                if conn.from_comp == comp_name: 
                    # Flow OUT of this volume
                    mass_out += conn.last_mdot * dt
            
            # Calculate inlet temperature (enthalpy-weighted)
            if mass_in > 1e-10:
                H_in_avg = enthalpy_in / mass_in
                T_in = H_in_avg / comp.state.Cp  # Approximate
            else:
                T_in = comp.state.temperature
            
            # Update volume state
            if hasattr(comp, 'update_state'):
                comp.update_state(dt, mass_in, T_in, mass_out)

    def get_results(self) -> Dict:
        """
        Get current simulation results
        
        Returns: 
            Dict with all component/stream properties
        """
        results = {}
        
        # Component states
        for comp_name, comp in self.component_instances.items():
            if comp.state is not None:
                results[f'{comp_name}_pressure'] = comp.state.pressure / 1e5  # bar
                results[f'{comp_name}_temperature'] = comp.state.temperature - 273.15  # °C
                
                if comp.state.mass is not None:
                    results[f'{comp_name}_mass'] = comp.state.mass  # kg
                
                # Gas properties
                results[f'{comp_name}_MW'] = comp.state.MW
                results[f'{comp_name}_Z'] = comp.state.Z
                results[f'{comp_name}_rho'] = comp.state.rho
                results[f'{comp_name}_mu'] = comp.state.mu * 1e6  # μPa·s
                results[f'{comp_name}_gamma'] = comp.state.gamma
        
        # Stream flows and properties
        for conn in self.stream_connections:
            stream_name = conn.stream_name
            
            # Mass flow rate
            results[f'{stream_name}_flow'] = conn.last_mdot  # kg/s
            
            # Stream properties (from upstream)
            if conn.upstream_state:
                results[f'{stream_name}_pressure'] = conn.upstream_state.pressure / 1e5  # bar
                results[f'{stream_name}_temperature'] = conn.upstream_state.temperature - 273.15  # °C
                results[f'{stream_name}_enthalpy'] = conn.upstream_state.H  # J/kg
                
                # Volumetric flow rate
                if conn.upstream_state.rho and conn.upstream_state.rho > 0:
                    vol_flow_m3s = conn.last_mdot / conn.upstream_state.rho
                    results[f'{stream_name}_vol_flow'] = vol_flow_m3s * 60000  # L/min
                else:
                    results[f'{stream_name}_vol_flow'] = 0.0
            else:
                results[f'{stream_name}_pressure'] = 0.0
                results[f'{stream_name}_temperature'] = 0.0
                results[f'{stream_name}_enthalpy'] = 0.0
                results[f'{stream_name}_vol_flow'] = 0.0
        
        return results