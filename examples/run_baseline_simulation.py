"""
Generate baseline reference data from existing single_seal_simulator.py
This will be our "ground truth" for validation.

Author: mgole1031
Date: 2025-12-22
"""

import sys
import json
import time
from datetime import datetime

import sys
import os

# Get the parent directory (where single_seal_simulator.py lives)
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)

print(f"Looking for single_seal_simulator.py in: {parent_dir}")
print(f"Files in that directory: {os.listdir(parent_dir)[:10]}")  # Show first 10 files

# Import your existing simulator
from single_seal_simulator import SingleSealSimulator

def create_test_config():
    """Standard test configuration for validation"""
    return {
        'seal_type': 'Single',
        'gas_compositions': {
            'process_gas': {
                'components': ['Methane', 'Ethane', 'Nitrogen'],
                'mole_fractions': [0.70, 0.20, 0.10],
                'pressure':  15.0,
                'pressure_unit': 'bar',
                'temperature': 40.0,
                'temperature_unit': '°C'
            },
            'seal_gas': {
                'components': ['Methane', 'Ethane', 'Nitrogen'],
                'mole_fractions':  [0.70, 0.20, 0.10],
                'pressure': 15.1,
                'pressure_unit':  'bar',
                'temperature': 40.0,
                'temperature_unit': '°C'
            }
        },
        'volumes': {
            'unit': 'L',
            'seal_cavity_1': 2.0,
            'annulus_1': 1.0,
            'vent_1': 0.5
        },
        'geometry': {
            'gap': 10.0,
            'gap_unit': 'μm',
            'diameter': 150.0,
            'width': 15.0
        },
        'flow_paths': {
            'num_inlet_ports': 1,
            'use_multistage_inlet': True,
            'inlet_stage1':  {
                'width': 0.491,
                'width_unit': 'in',
                'length': 0.5,
                'length_unit':  'in',
                'equiv_dia': 0.712
            },
            'inlet_stage2': {
                'num_holes': 18,
                'hole_dia': 0.3346,
                'hole_dia_unit': 'in',
                'hole_depth': 0.25,
                'hole_depth_unit': 'in',
                'Cd': 0.62,
                'equiv_dia': 1.4198
            },
            'lab_shaft_od': 150.0,
            'lab_shaft_od_unit': 'mm',
            'lab_clearance': 0.3,
            'lab_clearance_unit': 'mm',
            'lab_length': 50.0,
            'lab_length_unit': 'mm',
            'lab_teeth': 10,
            'num_vent_orifices': 1,
            'use_multistage_vent': True,
            'vent_stage1': {
                'num_holes': 1,
                'hole_dia':  0.280,
                'hole_dia_unit': 'in',
                'hole_depth': 0.20,
                'hole_depth_unit': 'in',
                'Cd': 0.62,
                'equiv_dia':  0.974
            },
            'vent_stage2': {
                'width': 0.350,
                'width_unit':  'in',
                'length': 0.4,
                'length_unit':  'in',
                'equiv_dia': 0.580
            }
        },
        'valve_config': {
            'enabled': False
        },
        'psv_config': {
            'enabled': False
        },
        'initial_conditions': {
            'P_cavity': 10.0,
            'P_cavity_unit': 'bar',
            'T_cavity': 30.0,
            'T_cavity_unit': '°C',
            'P_annulus': 5.0,
            'P_annulus_unit': 'bar',
            'T_annulus': 28.0,
            'T_annulus_unit': '°C',
            'P_vent': 2.0,
            'P_vent_unit': 'bar',
            'T_vent': 25.0,
            'T_vent_unit':  '°C'
        },
        'simulation_params': {
            'unit': 's',
            'dt': '0.0001',      # 0.1 ms time step
            'rt': '0.1',         # Record every 0.1s
            'tt': '10.0'         # Total 10 seconds
        },
        'fidelity': 'Low'  # For speed
    }


def run_baseline():
    """Run baseline simulation and save results"""
    
    print("="*80)
    print("GENERATING BASELINE REFERENCE DATA")
    print("="*80)
    print()
    
    # Create simulator
    print("Creating simulator...")
    simulator = SingleSealSimulator()
    
    # Get test config
    config = create_test_config()
    
    # Initialize
    print("Initializing...")
    success = simulator.initialize(config)
    
    if not success:
        print("❌ Initialization failed!")
        logs = simulator.get_logs()
        for log in logs:
            print(log)
        return None
    
    print("✓ Initialization successful")
    print()
    
    # Start simulation
    print("Running simulation...")
    print("This will take ~30-60 seconds...")
    start_time = time.time()
    
    simulator.start()
    
    # Wait for completion
    while simulator.is_running:
        time.sleep(0.5)
    
    elapsed = time.time() - start_time
    print(f"✓ Simulation complete in {elapsed:.1f}s")
    print()
    
    # Get results
    results = simulator.get_results()
    print(f"✓ Generated {len(results)} data points")
    
    # Package data
    baseline_data = {
        'metadata': {
            'generated_by': 'mgole1031',
            'timestamp': datetime.utcnow().isoformat(),
            'simulator_version': 'single_seal_simulator.py v2.1',
            'elapsed_time_seconds': elapsed,
            'num_datapoints':  len(results)
        },
        'config': config,
        'results':  results
    }
    
    # Save to JSON
    # Save to JSON
    output_file = 'tests/reference_data/single_seal_baseline.json'
    print(f"Saving to {output_file}...")

    # Create directory if it doesn't exist
    import os
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(baseline_data, f, indent=2)
    
    print("✓ Baseline data saved!")
    print()
    
    # Print summary
    print("="*80)
    print("BASELINE SUMMARY")
    print("="*80)
    print(f"Initial Conditions:")
    print(f"  Cavity:   P = {results[0]['P_cavity']:.4f} bar, T = {results[0]['T_cavity']:.2f}°C")
    print(f"  Annulus: P = {results[0]['P_annulus']:.4f} bar, T = {results[0]['T_annulus']:.2f}°C")
    print(f"  Vent:    P = {results[0]['P_vent']:.4f} bar, T = {results[0]['T_vent']:.2f}°C")
    print()
    print(f"Final Conditions (t={results[-1]['time']:.2f}s):")
    print(f"  Cavity:  P = {results[-1]['P_cavity']:.4f} bar, T = {results[-1]['T_cavity']:.2f}°C")
    print(f"  Annulus: P = {results[-1]['P_annulus']:.4f} bar, T = {results[-1]['T_annulus']:.2f}°C")
    print(f"  Vent:    P = {results[-1]['P_vent']:.4f} bar, T = {results[-1]['T_vent']:.2f}°C")
    print()
    print(f"Average Flows:")
    avg_inlet = sum(r['mdot_inlet'] for r in results) / len(results)
    avg_lab = sum(r['mdot_lab'] for r in results) / len(results)
    avg_seal = sum(r['mdot_seal_leak'] for r in results) / len(results)
    avg_vent = sum(r['mdot_vent_orifice'] for r in results) / len(results)
    print(f"  Inlet:     {avg_inlet*1000:.4f} g/s")
    print(f"  Labyrinth: {avg_lab*1000:.4f} g/s")
    print(f"  Seal Leak: {avg_seal*1000:.4f} g/s")
    print(f"  Vent:      {avg_vent*1000:.4f} g/s")
    print("="*80)
    
    return baseline_data


if __name__ == "__main__":
    baseline = run_baseline()
    
    if baseline:
        print()
        print("✅ SUCCESS!  Baseline reference data generated.")
        print("   You can now use this to validate the modular implementation.")
    else:
        print()
        print("❌ FAILED to generate baseline data.")
        sys.exit(1)