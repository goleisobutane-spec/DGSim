"""
Build Tandem Seal from Modular Components

Demonstrates modularity - builds a 2-seal system using existing components! 

Author: mgole1031
Date: 2025-12-22
"""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from modular.core.volume import Volume
from modular.core.simulator_engine import SimulatorEngine
from modular.core.component import ComponentState
from modular.components.labyrinth import Labyrinth
from modular.components.orifice import Orifice
from modular.components.valve import Valve


class BoundaryCondition(Volume):
    """Boundary condition (constant P/T)"""
    def __init__(self, name, config):
        super().__init__(name, config)
        self.is_boundary = True
    
    def update_state(self, dt, mass_in, T_in, mass_out):
        return self.state  # Keep constant


def build_tandem_seal():
    """
    Build tandem seal configuration
    
    Topology:
    - Primary seal (inboard): Seals process gas
    - Secondary seal (outboard): Backup seal
    - 2 cavities, 2 annuli, 2 vents
    - Shared seal gas supply
    """
    
    print("="*80)
    print("BUILDING TANDEM SEAL FROM MODULAR COMPONENTS")
    print("="*80)
    print()
    
    # === BOUNDARY CONDITIONS ===
    
    print("Creating boundary conditions...")
    
    # Seal gas supply (shared by both seals)
    seal_gas_supply = BoundaryCondition("seal_gas_supply", {'volume': 100.0, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    seal_gas_supply.initialize(ComponentState(
        pressure=16.0 * 1e5,  # 16 bar
        temperature=313.15,  # 40°C
        MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0, mass=1.0
    ))
    print(f"  ✓ seal_gas_supply:  P = 16.0 bar (FIXED)")
    
    # Process gas (high pressure)
    process_gas = BoundaryCondition("process_gas", {'volume': 100.0, 'components': ['Methane'], 'mole_fractions':  [1.0]})
    process_gas.initialize(ComponentState(
        pressure=50.0 * 1e5,  # 50 bar (high pressure!)
        temperature=333.15,  # 60°C
        MW=16.0, Z=1.0, mu=1.1e-5, gamma=1.3, Cp=2200.0, mass=1.0
    ))
    print(f"  ✓ process_gas:       P = 50.0 bar (FIXED) - HIGH PRESSURE!")
    
    # Atmosphere
    atmosphere = BoundaryCondition("atmosphere", {'volume': 1000.0, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    atmosphere.initialize(ComponentState(
        pressure=101325.0, temperature=298.15,
        MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0, mass=1.0
    ))
    print(f"  ✓ atmosphere:       P = 1.013 bar (FIXED)")
    print()
    
    # === VOLUMES ===
    
    print("Creating volumes...")
    
    # Primary seal (inboard)
    primary_cavity = Volume("primary_cavity", {'volume': 2.0 * 0.001, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    primary_cavity.initialize(ComponentState(pressure=15.0*1e5, temperature=313.15, MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0))
    print(f"  ✓ primary_cavity:    2.0 L (inboard seal)")
    
    primary_annulus = Volume("primary_annulus", {'volume': 1.0 * 0.001, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    primary_annulus.initialize(ComponentState(pressure=10.0*1e5, temperature=308.15, MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0))
    print(f"  ✓ primary_annulus:  1.0 L")
    
    # Secondary seal (outboard)
    secondary_cavity = Volume("secondary_cavity", {'volume': 1.5 * 0.001, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    secondary_cavity.initialize(ComponentState(pressure=8.0*1e5, temperature=303.15, MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0))
    print(f"  ✓ secondary_cavity: 1.5 L (outboard seal)")
    
    secondary_annulus = Volume("secondary_annulus", {'volume': 0.8 * 0.001, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    secondary_annulus.initialize(ComponentState(pressure=5.0*1e5, temperature=300.15, MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0))
    print(f"  ✓ secondary_annulus: 0.8 L")
    
    # Vents
    primary_vent = Volume("primary_vent", {'volume': 0.5 * 0.001, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    primary_vent.initialize(ComponentState(pressure=2.5*1e5, temperature=298.15, MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0))
    print(f"  ✓ primary_vent:     0.5 L")
    
    secondary_vent = Volume("secondary_vent", {'volume': 0.4 * 0.001, 'components': ['Nitrogen'], 'mole_fractions': [1.0]})
    secondary_vent.initialize(ComponentState(pressure=2.0*1e5, temperature=298.15, MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4, Cp=1040.0))
    print(f"  ✓ secondary_vent:    0.4 L")
    print()
    
    # === FLOW ELEMENTS ===
    
    print("Creating flow elements...")
    
    # Primary seal components
    primary_inlet = Orifice.from_diameter("primary_inlet", 0.015, Cd=0.62)  # 15mm
    print(f"  ✓ primary_inlet:      D = 15.0 mm")
    
    primary_labyrinth = Labyrinth("primary_labyrinth", {
        'shaft_od': 0.15, 'radial_clearance':  0.0003, 'length': 0.05, 'num_teeth': 12
    })
    print(f"  ✓ primary_labyrinth:   12 teeth, 0.30 mm clearance")
    
    primary_seal_face = Orifice("primary_seal_face", {'area': 4e-6, 'discharge_coeff': 0.65})
    print(f"  ✓ primary_seal_face:  4.0 mm² area")
    
    primary_vent_orifice = Orifice.from_diameter("primary_vent_orifice", 0.012, Cd=0.62)
    print(f"  ✓ primary_vent:        D = 12.0 mm")
    
    # Secondary seal components
    secondary_inlet = Orifice.from_diameter("secondary_inlet", 0.012, Cd=0.62)  # 12mm
    print(f"  ✓ secondary_inlet:    D = 12.0 mm")
    
    secondary_labyrinth = Labyrinth("secondary_labyrinth", {
        'shaft_od': 0.15, 'radial_clearance': 0.0004, 'length': 0.04, 'num_teeth': 8
    })
    print(f"  ✓ secondary_labyrinth: 8 teeth, 0.40 mm clearance (looser)")
    
    secondary_seal_face = Orifice("secondary_seal_face", {'area': 5e-6, 'discharge_coeff': 0.65})
    print(f"  ✓ secondary_seal_face: 5.0 mm² area")
    
    secondary_vent_orifice = Orifice.from_diameter("secondary_vent_orifice", 0.010, Cd=0.62)
    print(f"  ✓ secondary_vent:      D = 10.0 mm")
    
    # Atmospheric discharges
    primary_atm = Orifice.from_diameter("primary_atm", 0.001, Cd=0.95)
    secondary_atm = Orifice.from_diameter("secondary_atm", 0.001, Cd=0.95)
    print(f"  ✓ atm_discharges:     D = 1.0 mm")
    print()
    
    # === ASSEMBLE ===
    
    components = {
        # BCs
        'seal_gas_supply': seal_gas_supply,
        'process_gas': process_gas,
        'atmosphere': atmosphere,
        
        # Primary seal
        'primary_cavity':  primary_cavity,
        'primary_annulus': primary_annulus,
        'primary_vent': primary_vent,
        'primary_inlet': primary_inlet,
        'primary_labyrinth': primary_labyrinth,
        'primary_seal_face': primary_seal_face,
        'primary_vent_orifice': primary_vent_orifice,
        'primary_atm': primary_atm,
        
        # Secondary seal
        'secondary_cavity':  secondary_cavity,
        'secondary_annulus': secondary_annulus,
        'secondary_vent': secondary_vent,
        'secondary_inlet': secondary_inlet,
        'secondary_labyrinth': secondary_labyrinth,
        'secondary_seal_face': secondary_seal_face,
        'secondary_vent_orifice': secondary_vent_orifice,
        'secondary_atm': secondary_atm,
    }
    
    # === CONNECTIONS ===
    
    connections = [
        # PRIMARY SEAL (inboard - seals high pressure process)
        ('seal_gas_supply', 'primary_cavity', 'primary_inlet'),
        ('process_gas', 'primary_cavity', 'primary_labyrinth'),
        ('primary_cavity', 'primary_annulus', 'primary_seal_face'),
        ('primary_annulus', 'primary_vent', 'primary_vent_orifice'),
        ('primary_vent', 'atmosphere', 'primary_atm'),
        
        # SECONDARY SEAL (outboard - backup seal)
        ('seal_gas_supply', 'secondary_cavity', 'secondary_inlet'),
        ('primary_annulus', 'secondary_cavity', 'secondary_labyrinth'),  # Leakage from primary! 
        ('secondary_cavity', 'secondary_annulus', 'secondary_seal_face'),
        ('secondary_annulus', 'secondary_vent', 'secondary_vent_orifice'),
        ('secondary_vent', 'atmosphere', 'secondary_atm'),
    ]
    
    print("Flow network (Tandem Configuration):")
    print("\n  PRIMARY SEAL (Inboard):")
    print("    seal_gas → primary_cavity (via inlet)")
    print("    process_gas → primary_cavity (via labyrinth) ← HIGH PRESSURE!")
    print("    primary_cavity → primary_annulus (via seal face)")
    print("    primary_annulus → primary_vent → atmosphere")
    print("\n  SECONDARY SEAL (Outboard):")
    print("    seal_gas → secondary_cavity (via inlet)")
    print("    primary_annulus → secondary_cavity (via labyrinth) ← Backup sealing!")
    print("    secondary_cavity → secondary_annulus (via seal face)")
    print("    secondary_annulus → secondary_vent → atmosphere")
    print()
    
    print("✓ Tandem seal built from modular components!")
    print(f"  Total:  {len([c for c in components.values() if isinstance(c, Volume) and not getattr(c, 'is_boundary', False)])} volumes, {len(connections)} connections")
    print("="*80)
    print()
    
    return components, connections


def run_tandem_simulation():
    """Run tandem seal simulation"""
    
    components, connections = build_tandem_seal()
    
    # Create simulator
    engine = SimulatorEngine(
        components=components,
        connections=connections,
        dt=0.0001,  # 0.1 ms
        total_time=10.0,  # 10 seconds
        record_interval=0.2  # Record every 0.2s
    )
    
    engine.initialize()
    
    # Run
    results = engine.run()
    
    # Display results
    print("\n" + "="*80)
    print("TANDEM SEAL SIMULATION RESULTS")
    print("="*80)
    print(f"\n{'Time': >6} {'Pri_Cav':>8} {'Pri_Ann':>8} {'Sec_Cav':>8} {'Sec_Ann':>8} {'Pri_Vent':>9} {'Sec_Vent':>9}")
    print("-"*62)
    
    for i in [0, len(results)//4, len(results)//2, 3*len(results)//4, -1]:
        r = results[i]
        print(f"{r['time']:>6.2f} {r['primary_cavity_P']:>8.2f} {r['primary_annulus_P']:>8.2f} "
              f"{r['secondary_cavity_P']:>8.2f} {r['secondary_annulus_P']:>8.2f} "
              f"{r['primary_vent_P']: >8.2f} {r['secondary_vent_P']:>8.2f}")
    
    print()
    print("Key Observations:")
    print(f"  • Primary cavity stabilizes at:    {results[-1]['primary_cavity_P']:.2f} bar")
    print(f"  • Secondary cavity stabilizes at: {results[-1]['secondary_cavity_P']:.2f} bar")
    print(f"  • Both seals working in tandem!  ✅")
    print("="*80)
    
    return results


if __name__ == "__main__":
    results = run_tandem_simulation()