
from schemas import MissingItem
from risk_engine import assess_missing_risks

test_items = [
    MissingItem(field="Visual design preference", risk="med"),
    MissingItem(field="Project deadline", risk="med"),
    MissingItem(field="Database technology", risk="med"),
    MissingItem(field="Unknown information", risk="med")
]

results = assess_missing_risks(test_items)

print("\nRisk assessment results:")

for item in results:
    print(f"{item.risk.upper()} - {item.field}")

expected_order = ["high", "med", "med", "low"]
actual_order = [item.risk for item in results]

if actual_order == expected_order:
    print("\nRISK ENGINE TEST PASSED")
else:
    print("\nRISK ENGINE TEST FAILED")
