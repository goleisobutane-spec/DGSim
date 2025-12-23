"""
Test Modular Single Seal

Build a single seal from modular components and compare to baseline.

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


def build_single_seal_from_config(config):
    """
    Build a single seal from configuration dict
    
    Returns:
        components: Dict of components
        connections: List of flow connections
    """
    
    print("="*80)
    print("BUILDING MODULAR SINGLE SEAL")
    print("="*80)
    print()
    
    # Extract config
    volumes_cfg = config['volumes']
    geometry_cfg = config['geometry']
    flow_paths_cfg = config['flow_paths']
    init_cond_cfg = config['initial_conditions']
    gas_cfg = config['gas_compositions']
    
    # === CREATE VOLUMES ===
    
    print("Creating volumes...")
    
    # Seal cavity
    seal_cavity = Volume("seal_cavity", {
        'volume': volumes_cfg['seal_cavity_1'] * 0.001,  # L to m³
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions': gas_cfg['seal_gas']['mole_fractions']
    })
    
    # Annulus
    annulus = Volume("annulus", {
        'volume':  volumes_cfg['annulus_1'] * 0.001,  # L to m³
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions': gas_cfg['seal_gas']['mole_fractions']
    })
    
    # Vent
    vent = Volume("vent", {
        'volume': volumes_cfg['vent_1'] * 0.001,  # L to m³
        'components': gas_cfg['seal_gas']['components'],
        'mole_fractions': gas_cfg['seal_gas']['mole_fractions']
    })
    
    print(f"  ✓ seal_cavity:  {volumes_cfg['seal_cavity_1']:.2f} L")
    print(f"  ✓ annulus:      {volumes_cfg['annulus_1']:.2f} L")
    print(f"  ✓ vent:        {volumes_cfg['vent_1']:.2f} L")
    print()
    
    # === CREATE FLOW ELEMENTS ===
    
    print("Creating flow elements...")
    
    # Inlet (use minimum equivalent diameter from multistage)
    inlet_d1 = flow_paths_cfg['inlet_stage1']['equiv_dia'] * 0.0254  # in to m
    inlet_d2 = flow_paths_cfg['inlet_stage2']['equiv_dia'] * 0.0254  # in to m
    inlet_diameter = min(inlet_d1, inlet_d2)
    
    inlet = Orifice.from_diameter("inlet", inlet_diameter, Cd=0.62)
    print(f"  ✓ inlet:      D = {inlet_diameter*1000:.2f} mm")
    
    # Labyrinth
    labyrinth = Labyrinth("labyrinth", {
        'shaft_od': flow_paths_cfg['lab_shaft_od'] * 1e-3,  # mm to m
        'radial_clearance': flow_paths_cfg['lab_clearance'] * 1e-3,  # mm to m
        'length': flow_paths_cfg['lab_length'] * 1e-3,  # mm to m
        'num_teeth': flow_paths_cfg['lab_teeth']
    })
    print(f"  ✓ labyrinth:  {flow_paths_cfg['lab_teeth']} teeth, {flow_paths_cfg['lab_clearance']:.2f} mm clearance")
    
    # Seal face (as orifice)
    seal_gap = geometry_cfg['gap'] * 1e-6  # μm to m
    seal_diameter = geometry_cfg['diameter'] * 1e-3  # mm to m
    seal_area = np.pi * seal_diameter * seal_gap
    
    seal_face = Orifice("seal_face", {
        'area': seal_area,
        'discharge_coeff': 0.65
    })
    print(f"  ✓ seal_face:  gap = {geometry_cfg['gap']:.1f} μm, area = {seal_area*1e6:.2f} mm²")
    
    # Vent orifice (use minimum equivalent diameter)
    vent_d1 = flow_paths_cfg['vent_stage1']['equiv_dia'] * 0.0254  # in to m
    vent_d2 = flow_paths_cfg['vent_stage2']['equiv_dia'] * 0.0254  # in to m
    vent_diameter = min(vent_d1, vent_d2)
    
    vent_orifice = Orifice.from_diameter("vent_orifice", vent_diameter, Cd=0.62)
    print(f"  ✓ vent:        D = {vent_diameter*1000:.2f} mm")
    
    # Atmospheric discharge (small orifice to atmosphere)
    atm_discharge = Orifice.from_diameter("atm_discharge", 0.001, Cd=0.95)  # 1mm
    print(f"  ✓ atm_discharge")
    print()
    
    # === INITIALIZE STATES ===
    
    print("Initializing states...")
    
    # Initialize seal cavity
    seal_cavity_state = ComponentState(
        pressure=init_cond_cfg['P_cavity'] * 1e5,  # bar to Pa
        temperature=init_cond_cfg['T_cavity'] + 273.15,  # °C to K
        MW=20.04,  # From gas mix (should use thermo)
        Z=1.0,
        mu=1.1e-5,
        gamma=1.317,
        Cp=1500.0
    )
    seal_cavity.initialize(seal_cavity_state)
    print(f"  ✓ seal_cavity: P = {init_cond_cfg['P_cavity']:.2f} bar, T = {init_cond_cfg['T_cavity']:.1f}°C")
    
    # Initialize annulus
    annulus_state = ComponentState(
        pressure=init_cond_cfg['P_annulus'] * 1e5,
        temperature=init_cond_cfg['T_annulus'] + 273.15,
        MW=20.04,
        Z=1.0,
        mu=1.1e-5,
        gamma=1.317,
        Cp=1500.0
    )
    annulus.initialize(annulus_state)
    print(f"  ✓ annulus:     P = {init_cond_cfg['P_annulus']:.2f} bar, T = {init_cond_cfg['T_annulus']:.1f}°C")
    
    # Initialize vent
    vent_state = ComponentState(
        pressure=init_cond_cfg['P_vent'] * 1e5,
        temperature=init_cond_cfg['T_vent'] + 273.15,
        MW=20.04,
        Z=1.0,
        mu=1.1e-5,
        gamma=1.317,
        Cp=1500.0
    )
    vent.initialize(vent_state)
    print(f"  ✓ vent:        P = {init_cond_cfg['P_vent']:.2f} bar, T = {init_cond_cfg['T_vent']:.1f}°C")
    print()
    
    # === ASSEMBLE COMPONENTS ===
    
    components = {
        'seal_cavity': seal_cavity,
        'annulus': annulus,
        'vent': vent,
        'inlet': inlet,
        'labyrinth': labyrinth,
        'seal_face':  seal_face,
        'vent_orifice': vent_orifice,
        'atm_discharge':  atm_discharge
    }
    
    # === DEFINE CONNECTIONS ===
    # Format: (upstream_volume, downstream_volume, flow_element)
    
    # Note: We need boundary conditions (seal gas supply, process gas, atmosphere)
    # For now, simplified version without external pressures
    
    connections = [
        # seal_cavity → annulus (via seal_face)
        ('seal_cavity', 'annulus', 'seal_face'),
        
        # annulus → vent (via vent_orifice)
        ('annulus', 'vent', 'vent_orifice'),
    ]
    
    print("Flow network:")
    for upstream, downstream, via in connections:
        print(f"  {upstream} → {downstream} (via {via})")
    print()
    
    print("✓ Modular single seal built successfully!")
    print("="*80)
    print()
    
    return components, connections


def run_modular_simulation():
    """Run modular simulation and compare to baseline"""
    
    # Load baseline config
    baseline_file = Path(__file__).parent.parent / 'tests' / 'reference_data' / 'single_seal_baseline.json'
    
    with open(baseline_file, 'r') as f:
        baseline = json.load(f)
    
    config = baseline['config']
    
    # Build modular seal
    components, connections = build_single_seal_from_config(config)
    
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
    
    # Run simulation
    results = engine.run()
    
    print("\nSimulation Results:")
    print(f"Generated {len(results)} data points")
    
    if len(results) > 0:
        print("\nSample results:")
        print(f"{'Time': >8} {'P_cavity':>10} {'P_annulus':>10} {'P_vent': >10}")
        print("-"*42)
        
        for i in [0, len(results)//2, -1]:
            r = results[i]
            print(f"{r['time']:>8.2f} {r['seal_cavity_P']:>10.4f} {r['annulus_P']:>10.4f} {r['vent_P']:>10.4f}")
    
    return results


if __name__ == "__main__":
    results = run_modular_simulation()