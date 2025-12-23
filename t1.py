"""Test gas properties calculator"""

from modular.core.gas_properties import calculate_gas_properties

# Test 1: Pure methane
print("=" * 60)
print("TEST 1: Pure Methane at 15 bar, 40°C")
print("=" * 60)
props = calculate_gas_properties(
    P_bar=15.0, 
    T_C=40.0,
    components=['Methane'],
    mole_fractions=[1.0]
)

for key, value in props.items():
    print(f"{key:12s}: {value}")

# Test 2: Natural gas mixture
print("\n" + "=" * 60)
print("TEST 2: Natural Gas (90% CH4, 10% N2) at 15 bar, 40°C")
print("=" * 60)
props = calculate_gas_properties(
    P_bar=15.0, 
    T_C=40.0,
    components=['Methane', 'Nitrogen'],
    mole_fractions=[0.9, 0.1]
)

for key, value in props.items():
    print(f"{key:12s}: {value}")

# Test 3: High pressure
print("\n" + "=" * 60)
print("TEST 3: Methane at 100 bar, 60°C (high pressure)")
print("=" * 60)
props = calculate_gas_properties(
    P_bar=100.0, 
    T_C=60.0,
    components=['Methane'],
    mole_fractions=[1.0]
)

for key, value in props.items():
    print(f"{key:12s}: {value}")

print("\n✅ All tests completed!")