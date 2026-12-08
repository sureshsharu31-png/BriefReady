
QUESTION_TEMPLATES = {
    "scope": "What are the exact features, user roles, and deliverables required? Please also confirm the preferred technology, database, hosting, and integrations.",

    "timeline": "What is the expected project deadline and budget?",

    "content": "Who will provide the content, images, documents, and other required materials? Who owns these assets?",

    "style": "Do you have preferred colours, fonts, layouts, or design references?"
}


def generate_questions(missing_items):
    questions = []
    added_tiers = set()

    for item in missing_items:
        field = item.field.lower()

        if any(word in field for word in [
            "feature", "scope", "functionality", "deliverable",
            "purpose", "objective", "user role", "framework",
            "database", "hosting", "deployment", "technology",
            "platform", "payment", "gateway", "security",
            "integration"
        ]):
            tier = 1
            category = "Scope"
            template = QUESTION_TEMPLATES["scope"]

        elif any(word in field for word in [
            "timeline", "deadline", "budget", "cost"
        ]):
            tier = 2
            category = "Timeline"
            template = QUESTION_TEMPLATES["timeline"]

        elif any(word in field for word in [
            "content", "ownership", "ip", "assets", "documents"
        ]):
            tier = 3
            category = "Content"
            template = QUESTION_TEMPLATES["content"]

        elif any(word in field for word in [
            "design", "visual", "colour", "color",
            "font", "style", "ui"
        ]):
            tier = 4
            category = "Style"
            template = QUESTION_TEMPLATES["style"]

        else:
            continue

        if tier not in added_tiers:
            questions.append({
                "tier": tier,
                "category": category,
                "question": template
            })
            added_tiers.add(tier)

    questions.sort(key=lambda q: q["tier"])
    return questions
