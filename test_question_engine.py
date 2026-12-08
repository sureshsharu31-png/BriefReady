
from schemas import MissingItem
from question_engine import generate_questions

test_items = [
    MissingItem(field="Visual design preference", risk="low"),
    MissingItem(field="Project deadline", risk="high"),
    MissingItem(field="Content ownership", risk="med"),
    MissingItem(field="Database technology", risk="med")
]

questions = generate_questions(test_items)

print("\nGenerated client questions:\n")

for question in questions:
    print(f"Tier {question['tier']} - {question['category']}")
    print(question["question"])
    print()

expected_order = [1, 2, 3, 4]
actual_order = [q["tier"] for q in questions]

if actual_order == expected_order:
    print("QUESTION ENGINE TEST PASSED")
else:
    print("QUESTION ENGINE TEST FAILED")
