"""
Complete Modular Single Seal with Boundary Conditions

Author: mgole1031
Date: 2025-12-22
"""

import sys
from pathlib import Path
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from modular.core.volume import Volume
from modular.core.simulator_engine import SimulatorEngine
from modular.core.component import ComponentState
from modular.components.labyrinth import Labyrinth
from modular.components.orifice import Orifice


class BoundaryCondition(Volume):
    """
    Boundary condition (constant pressure/temperature source or sink)
    
    Acts like a volume but pressure/temperature never change.
    Used for: 
    - Seal gas supply
    - Process gas
    - Atmosphere
    """
    
    def __init__(self, name:  str, config):
        super().__init__(name, config)
        self.is_boundary = True
    
    def update_state(self, dt, mass_in, T_in, mass_out):
        """
        Boundary conditions don't update - they're fixed! 
        """
        # Keep state constant (infinite reservoir)
        return self.state


def build_complete_single_seal(config):
    """
    Build complete single seal with boundary conditions
    """
    
    print("="*80)
    print("BUILDING COMPLETE MODULAR SINGLE SEAL")
    print("="*80)
    print()
    
    # Extract config
    volumes_cfg = config['volumes']
    geometry_cfg = config['geometry']
    flow_paths_cfg = config['flow_paths']
    init_cond_cfg = config['initial_conditions']
    gas_cfg = config['gas_compositions']
    
    # === CREATE BOUNDARY CONDITIONS ===
    
    print("Creating boundary conditions...")
    
    # Seal gas supply (constant pressure)
    seal_gas_supply = BoundaryCondition("seal_gas_supply", {
        'volume': 100.0,  # Large (doesn't matter for BC)
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions': gas_cfg['seal_gas']['mole_fractions']
    })
    seal_gas_supply_state = ComponentState(
        pressure=gas_cfg['seal_gas']['pressure'] * 1e5,
        temperature=gas_cfg['seal_gas']['temperature'] + 273.15,
        MW=20.04,
        Z=1.0,
        mu=1.1e-5,
        gamma=1.317,
        Cp=1500.0,
        mass=1.0  # Doesn't matter
    )
    seal_gas_supply.initialize(seal_gas_supply_state)
    print(f"  ✓ seal_gas_supply: P = {gas_cfg['seal_gas']['pressure']:.2f} bar (FIXED)")
    
    # Process gas (constant pressure)
    process_gas = BoundaryCondition("process_gas", {
        'volume': 100.0,
        'components': gas_cfg['process_gas']['components'],
        'mole_fractions': gas_cfg['process_gas']['mole_fractions']
    })
    process_gas_state = ComponentState(
        pressure=gas_cfg['process_gas']['pressure'] * 1e5,
        temperature=gas_cfg['process_gas']['temperature'] + 273.15,
        MW=20.04,
        Z=1.0,
        mu=1.1e-5,
        gamma=1.317,
        Cp=1500.0,
        mass=1.0
    )
    process_gas.initialize(process_gas_state)
    print(f"  ✓ process_gas:      P = {gas_cfg['process_gas']['pressure']:.2f} bar (FIXED)")
    
    # Atmosphere (constant pressure)
    atmosphere = BoundaryCondition("atmosphere", {
        'volume': 1000.0,
        'components':  ['Nitrogen'],
        'mole_fractions': [1.0]
    })
    atm_state = ComponentState(
        pressure=101325.0,  # 1 atm
        temperature=298.15,  # 25°C
        MW=28.0,
        Z=1.0,
        mu=1.8e-5,
        gamma=1.4,
        Cp=1040.0,
        mass=1.0
    )
    atmosphere.initialize(atm_state)
    print(f"  ✓ atmosphere:      P = 1.013 bar (FIXED)")
    print()
    
    # === CREATE VOLUMES ===
    
    print("Creating volumes...")
    
    seal_cavity = Volume("seal_cavity", {
        'volume': volumes_cfg['seal_cavity_1'] * 0.001,
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions': gas_cfg['seal_gas']['mole_fractions']
    })
    
    annulus = Volume("annulus", {
        'volume':  volumes_cfg['annulus_1'] * 0.001,
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions': gas_cfg['seal_gas']['mole_fractions']
    })
    
    vent = Volume("vent", {
        'volume': volumes_cfg['vent_1'] * 0.001,
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions':  gas_cfg['seal_gas']['mole_fractions']
    })
    
    print(f"  ✓ seal_cavity:  {volumes_cfg['seal_cavity_1']:.2f} L")
    print(f"  ✓ annulus:      {volumes_cfg['annulus_1']:.2f} L")
    print(f"  ✓ vent:        {volumes_cfg['vent_1']:.2f} L")
    print()
    
    # === CREATE FLOW ELEMENTS ===
    
    print("Creating flow elements...")
    
    # Inlet
    inlet_d1 = flow_paths_cfg['inlet_stage1']['equiv_dia'] * 0.0254
    inlet_d2 = flow_paths_cfg['inlet_stage2']['equiv_dia'] * 0.0254
    inlet_diameter = min(inlet_d1, inlet_d2)
    inlet = Orifice.from_diameter("inlet", inlet_diameter, Cd=0.62)
    print(f"  ✓ inlet:      D = {inlet_diameter*1000:.2f} mm")
    
    # Labyrinth
    labyrinth = Labyrinth("labyrinth", {
        'shaft_od': flow_paths_cfg['lab_shaft_od'] * 1e-3,
        'radial_clearance':  flow_paths_cfg['lab_clearance'] * 1e-3,
        'length': flow_paths_cfg['lab_length'] * 1e-3,
        'num_teeth': flow_paths_cfg['lab_teeth']
    })
    print(f"  ✓ labyrinth:  {flow_paths_cfg['lab_teeth']} teeth")
    
    # Seal face
    seal_gap = geometry_cfg['gap'] * 1e-6
    seal_diameter = geometry_cfg['diameter'] * 1e-3
    seal_area = np.pi * seal_diameter * seal_gap
    seal_face = Orifice("seal_face", {
        'area': seal_area,
        'discharge_coeff': 0.65
    })
    print(f"  ✓ seal_face:  gap = {geometry_cfg['gap']:.1f} μm")
    
    # Vent orifice
    vent_d1 = flow_paths_cfg['vent_stage1']['equiv_dia'] * 0.0254
    vent_d2 = flow_paths_cfg['vent_stage2']['equiv_dia'] * 0.0254
    vent_diameter = min(vent_d1, vent_d2)
    vent_orifice = Orifice.from_diameter("vent_orifice", vent_diameter, Cd=0.62)
    print(f"  ✓ vent:         D = {vent_diameter*1000:.2f} mm")
    
    # Atmospheric discharge
    atm_discharge = Orifice.from_diameter("atm_discharge", 0.001, Cd=0.95)
    print(f"  ✓ atm_discharge: D = 1.00 mm")
    print()
    
    # === INITIALIZE STATES ===
    
    print("Initializing states...")
    
    seal_cavity_state = ComponentState(
        pressure=init_cond_cfg['P_cavity'] * 1e5,
        temperature=init_cond_cfg['T_cavity'] + 273.15,
        MW=20.04, Z=1.0, mu=1.1e-5, gamma=1.317, Cp=1500.0
    )
    seal_cavity.initialize(seal_cavity_state)
    print(f"  ✓ seal_cavity: P = {init_cond_cfg['P_cavity']:.2f} bar")
    
    annulus_state = ComponentState(
        pressure=init_cond_cfg['P_annulus'] * 1e5,
        temperature=init_cond_cfg['T_annulus'] + 273.15,
        MW=20.04, Z=1.0, mu=1.1e-5, gamma=1.317, Cp=1500.0
    )
    annulus.initialize(annulus_state)
    print(f"  ✓ annulus:     P = {init_cond_cfg['P_annulus']:.2f} bar")
    
    vent_state = ComponentState(
        pressure=init_cond_cfg['P_vent'] * 1e5,
        temperature=init_cond_cfg['T_vent'] + 273.15,
        MW=20.04, Z=1.0, mu=1.1e-5, gamma=1.317, Cp=1500.0
    )
    vent.initialize(vent_state)
    print(f"  ✓ vent:        P = {init_cond_cfg['P_vent']:.2f} bar")
    print()
    
    # === ASSEMBLE ===
    
    components = {
        # Boundary conditions
        'seal_gas_supply': seal_gas_supply,
        'process_gas': process_gas,
        'atmosphere':  atmosphere,
        
        # Volumes
        'seal_cavity':  seal_cavity,
        'annulus': annulus,
        'vent': vent,
        
        # Flow elements
        'inlet': inlet,
        'labyrinth': labyrinth,
        'seal_face': seal_face,
        'vent_orifice': vent_orifice,
        'atm_discharge': atm_discharge
    }
    
    # === CONNECTIONS ===
    
    connections = [
        # Seal gas supply → seal cavity (via inlet)
        ('seal_gas_supply', 'seal_cavity', 'inlet'),
        
        # Process gas → seal cavity (via labyrinth)
        ('process_gas', 'seal_cavity', 'labyrinth'),
        
        # Seal cavity → annulus (via seal face)
        ('seal_cavity', 'annulus', 'seal_face'),
        
        # Annulus → vent (via vent orifice)
        ('annulus', 'vent', 'vent_orifice'),
        
        # Vent → atmosphere (via atm discharge)
        ('vent', 'atmosphere', 'atm_discharge'),
    ]
    
    print("Flow network:")
    for upstream, downstream, via in connections:
        print(f"  {upstream} → {downstream} (via {via})")
    print()
    
    print("✓ Complete modular single seal built!")
    print("="*80)
    print()
    
    return components, connections


def run_complete_simulation():
    """Run complete modular simulation"""
    
    # Load baseline config
    baseline_file = Path(__file__).parent.parent / 'tests' / 'reference_data' / 'single_seal_baseline.json'
    
    with open(baseline_file, 'r') as f:
        baseline = json.load(f)
    
    config = baseline['config']
    
    # Build complete seal
    components, connections = build_complete_single_seal(config)
    
    # Create simulator
    sim_params = config['simulation_params']
    dt = float(sim_params['dt'])
    total_time = float(sim_params['tt'])
    record_interval = float(sim_params['rt'])
    
    engine = SimulatorEngine(
        components=components,
        connections=connections,
        dt=dt,
        total_time=total_time,
        record_interval=record_interval
    )
    
    engine.initialize()
    
    # Run
    results = engine.run()
    
    # Compare to baseline
    baseline_results = baseline['results']
    
    print("\n" + "="*80)
    print("COMPARISON TO BASELINE")
    print("="*80)
    print(f"{'Time':>8} {'Baseline P_cav':>15} {'Modular P_cav':>15} {'Error %':>10}")
    print("-"*58)
    
    for i in [0, len(results)//2, -1]:
        mod_r = results[i]
        base_r = baseline_results[i]
        
        error_pct = abs(mod_r['seal_cavity_P'] - base_r['P_cavity']) / base_r['P_cavity'] * 100
        
        print(f"{mod_r['time']:>8.2f} {base_r['P_cavity']:>15.4f} {mod_r['seal_cavity_P']:>15.4f} {error_pct: >10.2f}%")
    
    return results


if __name__ == "__main__":
    results = run_complete_simulation()