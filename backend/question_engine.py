
import json
from pathlib import Path


DEPENDENCIES_FILE = Path(__file__).resolve().parent / "dependencies.json"


QUESTION_TEMPLATES = {
    "Scope": {
        "category": "Scope",
        "question": "Please confirm the required technical stack, database, hosting platform, and whether optional integrations such as payment are in scope."
    },
    "Timeline": {
        "category": "Timeline",
        "question": "What is the expected deadline and budget for this project?"
    },
    "Content Ownership": {
        "category": "Content",
        "question": "Who will provide the content, assets, and other required materials?"
    },
    "Visual Preferences": {
        "category": "Style",
        "question": "Do you have any preferred colours, fonts, or design references?"
    },
}


def load_dependencies():
    with open(DEPENDENCIES_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def generate_questions(missing_items):
    dependencies = load_dependencies()

    questions = []
    added_tiers = set()

    # Process missing items in their existing priority order.
    for item in missing_items:
        field = item.field.lower()

        for dependency_name, details in dependencies.items():
            keywords = [
                keyword.lower()
                for keyword in details["keywords"]
            ]

            if not any(keyword in field for keyword in keywords):
                continue

            tier = details["tier"]

            if tier in added_tiers:
                break

            template = QUESTION_TEMPLATES.get(dependency_name)

            if template is None:
                break

            questions.append({
                "tier": tier,
                "category": template["category"],
                "question": template["question"]
            })

            added_tiers.add(tier)
            break

    questions.sort(key=lambda question: question["tier"])

    return questions
