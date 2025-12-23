"""
Generic Simulator Engine

Solves flow networks automatically given components and connections. 

Author: mgole1031
Date: 2025-12-22
"""

from typing import Dict, List, Tuple
import sys
from pathlib import Path
import time

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from modular.core.component import Component, ComponentState
from modular. core.volume import Volume


class SimulatorEngine:
    """
    Generic simulation engine for seal flow networks
    
    Given: 
    - List of components (volumes + flow elements)
    - Flow connections between them
    
    Automatically: 
    - Calculates flow rates
    - Updates volume states
    - Tracks results
    """
    
    def __init__(self, components: Dict[str, Component], 
                 connections: List[Tuple[str, str, str]],
                 dt: float = 0.0001,
                 total_time: float = 10.0,
                 record_interval: float = 0.1):
        """
        Initialize simulator engine
        
        Args: 
            components: Dict of {name: Component}
            connections: List of (upstream_vol, downstream_vol, flow_element)
            dt: Time step [s]
            total_time:  Total simulation time [s]
            record_interval: How often to record results [s]
        """
        
        self.components = components
        self.connections = connections
        
        self.dt = dt
        self. total_time = total_time
        self.record_interval = record_interval
        
        # Separate volumes from flow elements
        self.volumes = {name: comp for name, comp in components.items() 
                       if isinstance(comp, Volume)}
        
        self.flow_elements = {name: comp for name, comp in components. items() 
                             if not isinstance(comp, Volume)}
        
        # Simulation state
        self.time = 0.0
        self.is_running = False
        self. results = []
        
        print(f"Simulator Engine initialized:")
        print(f"  {len(self.volumes)} volumes")
        print(f"  {len(self.flow_elements)} flow elements")
        print(f"  {len(self.connections)} connections")
        print(f"  dt = {dt} s, total_time = {total_time} s")
    
    def initialize(self):
        """Initialize all components"""
        print("\nInitializing components...")
        
        for name, comp in self.components.items():
            if hasattr(comp, 'state') and comp.state:
                print(f"  {name}: P = {comp.state.pressure/1e5:.2f} bar, "
                      f"T = {comp.state.temperature-273.15:.1f}°C")
        
        print("✓ Initialization complete")
    
    def step(self):
        """
        Single time step
        
        1. Calculate all flow rates
        2. Update all volume states
        3. Increment time
        """
        
        # Storage for mass flows into/out of each volume
        volume_flows = {name: {'in': 0.0, 'out': 0.0, 'T_in': 300.0} 
                       for name in self.volumes. keys()}
        
        # Calculate flow through each connection
        flow_results = {}
        
        for upstream_name, downstream_name, flow_elem_name in self.connections:
            # Get states
            upstream_vol = self.volumes[upstream_name]
            downstream_vol = self.volumes[downstream_name]
            flow_elem = self.flow_elements[flow_elem_name]
            
            # Calculate flow
            mdot = flow_elem. calculate_flow(upstream_vol. state, downstream_vol.state)
            
            flow_results[flow_elem_name] = mdot
            
            # Update volume flows
            if mdot > 0:
                # Forward flow
                volume_flows[upstream_name]['out'] += mdot * self.dt
                volume_flows[downstream_name]['in'] += mdot * self.dt
                volume_flows[downstream_name]['T_in'] = upstream_vol.state.temperature
            elif mdot < 0:
                # Reverse flow
                volume_flows[downstream_name]['out'] += abs(mdot) * self.dt
                volume_flows[upstream_name]['in'] += abs(mdot) * self.dt
                volume_flows[upstream_name]['T_in'] = downstream_vol.state.temperature
        
        # Update all volumes
        for vol_name, vol in self.volumes.items():
            flows = volume_flows[vol_name]
            vol.update_state(
                dt=self.dt,
                mass_in=flows['in'],
                T_in=flows['T_in'],
                mass_out=flows['out']
            )
        
        # Increment time
        self.time += self.dt
        
        return flow_results
    
    def run(self):
        """Run full simulation"""
        print("\n" + "="*80)
        print("STARTING SIMULATION")
        print("="*80)
        
        self.is_running = True
        self.time = 0.0
        self.results = []
        
        t_record = 0.0
        step_count = 0
        
        start_time = time.time()
        last_progress_time = start_time
        
        while self.is_running and self.time < self.total_time:
            # Take step
            flow_results = self.step()
            step_count += 1
            
            # Record results
            if self.time >= t_record:
                result = {
                    'time':  self.time,
                    'flows': flow_results. copy()
                }
                
                # Add volume states
                for vol_name, vol in self.volumes.items():
                    result[f'{vol_name}_P'] = vol.state.pressure / 1e5  # bar
                    result[f'{vol_name}_T'] = vol. state.temperature - 273.15  # °C
                    result[f'{vol_name}_mass'] = vol.state.mass  # kg
                
                self. results.append(result)
                t_record += self.record_interval
            
            # Progress update every 5 seconds
            current_time = time.time()
            if current_time - last_progress_time > 5.0:
                elapsed = current_time - start_time
                progress_pct = (self.time / self.total_time) * 100
                steps_per_sec = step_count / elapsed if elapsed > 0 else 0
                eta = (self.total_time - self.time) / (self.time / elapsed) if self.time > 0 else 0
                
                print(f"⏱  Progress: {progress_pct:.1f}% | {steps_per_sec: ,. 0f} steps/s | ETA: {eta:.0f}s")
                last_progress_time = current_time
        
        # Final summary
        elapsed_time = time.time() - start_time
        steps_per_sec = step_count / elapsed_time if elapsed_time > 0 else 0
        
        self.is_running = False
        print("\n" + "="*80)
        print("SIMULATION COMPLETE")
        print("="*80)
        print(f"Total Steps:     {step_count:,}")
        print(f"Elapsed Time:   {elapsed_time:.2f} s")
        print(f"Performance:    {steps_per_sec: ,.0f} steps/s")
        print(f"Results Saved:  {len(self.results)} data points")
        print("="*80)
        
        return self.results
    
    def get_results(self) -> List[Dict]:
        """Get simulation results"""
        return self.results