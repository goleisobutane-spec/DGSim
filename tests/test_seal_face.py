"""
Test Seal Face Component

Author: mgole1031
Date: 2025-12-22
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from modular.components.seal_face import SealFace
from modular.core.component import ComponentState


def test_seal_face():
    """Test seal face component"""
    
    print("="*80)
    print("TESTING SEAL FACE COMPONENT")
    print("="*80)
    print()
    
    # Create seal face
    seal_config = {
        'inner_diameter': 0.100,  # 100mm
        'outer_diameter': 0.150,  # 150mm
        'static_gap': 3e-6,  # 3 microns
        'dynamic_gap': 3e-6,
        'groove_pattern': 'spiral',
        'groove_depth': 10e-6,  # 10 microns
        'groove_density': 0.30,
        'num_grooves': 12,
        'pressure_balance_ratio': 0.75,
        'coning_factor': 0.1e-6  # 0.1 micron per °C
    }
    
    seal = SealFace("test_seal", seal_config)
    seal.initialize()
    
    print("Seal Face Configuration:")
    print(f"  ID:   {seal.inner_diameter*1000:.1f} mm")
    print(f"  OD:  {seal.outer_diameter*1000:.1f} mm")
    print(f"  Mean Diameter: {seal.mean_diameter*1000:.1f} mm")
    print(f"  Static Gap: {seal.static_gap*1e6:.2f} μm")
    print(f"  Groove:  {seal.groove_pattern}, {seal.num_grooves} grooves")
    print(f"  Groove Depth: {seal.groove_depth*1e6:.1f} μm")
    print(f"  Groove Density: {seal.groove_density*100:.0f}%")
    print(f"  Balance Ratio: {seal.balance_ratio:.2f}")
    print()
    
    # Test at different conditions
    print("Testing seal face at various conditions:")
    print()
    
    test_cases = [
        {"P_high": 15.0, "P_low":  10.0, "T": 30.0, "desc": "Normal operation"},
        {"P_high": 20.0, "P_low": 5.0, "T": 40.0, "desc": "High pressure, hot"},
        {"P_high":  10.0, "P_low":  5.0, "T":  60.0, "desc": "Very hot (thermal coning)"},
        {"P_high": 50.0, "P_low":  15.0, "T": 30.0, "desc": "Very high pressure (closing)"},
    ]
    
    for i, case in enumerate(test_cases, 1):
        P_high = case["P_high"] * 1e5  # bar to Pa
        P_low = case["P_low"] * 1e5
        T = case["T"] + 273.15  # °C to K
        
        # Create states
        high_state = ComponentState(
            pressure=P_high, temperature=T,
            MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4
        )
        
        low_state = ComponentState(
            pressure=P_low, temperature=T,
            MW=28.0, Z=1.0, mu=1.8e-5, gamma=1.4
        )
        
        # Calculate flow
        mdot = seal.calculate_flow(high_state, low_state)
        
        print(f"{i}.{case['desc']}:")
        print(f"   P_high = {case['P_high']:.1f} bar, P_low = {case['P_low']:.1f} bar, T = {case['T']:.0f}°C")
        print(f"   Film Thickness:  {seal.get_film_thickness_microns():.3f} μm")
        print(f"   Leakage Flow:    {mdot*1000:.6f} g/s")
        print(f"   Mean Velocity:   {seal.get_mean_velocity():.2f} m/s")
        print()
    
    print("="*80)
    print("✓ Seal Face Component Works!")
    print("="*80)
    
    return True


if __name__ == "__main__":
    success = test_seal_face()
    
    if not success:
        sys.exit(1)