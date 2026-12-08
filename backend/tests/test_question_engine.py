from question_engine import generate_questions
from schemas import MissingItem, UnclearItem


def missing(field, risk="med"):
    return MissingItem(field=field, risk=risk)


def unclear(item, status="downgraded_hedged", note="", vague_terms=None):
    return UnclearItem(
        item=item,
        source_quote=item,
        span=(0, 1),
        status=status,
        risk="med",
        note=note,
        vague_terms=vague_terms or [],
    )


def test_one_question_per_missing_item():
    items = [
        missing("Project deadline"),
        missing("Budget"),
        missing("Content ownership"),
    ]

    questions = generate_questions(missing=items)

    assert len(questions) == 3
    assert all(question.priority == 3 for question in questions)


def test_conflicts_are_asked_first():
    conflict = {
        "rule_id": "database",
        "label": "database engine",
        "indexes": (0, 1),
        "values": ("MySQL", "PostgreSQL"),
        "items": ("Use MySQL", "Use PostgreSQL"),
    }

    questions = generate_questions(
        unclear=[unclear("Payment gateway")],
        missing=[missing("Project deadline")],
        conflicts=[conflict],
    )

    assert [question.priority for question in questions] == [1, 2, 3]
    assert "MySQL" in questions[0].question
    assert "PostgreSQL" in questions[0].question


def test_one_question_per_unclear_item():
    items = [
        unclear("Payment gateway"),
        unclear("Dark mode", status="downgraded_vague", vague_terms=["modern"]),
        unclear("Social login", status="guard_disagreement"),
    ]

    questions = generate_questions(unclear=items)

    assert len(questions) == 3
    assert all(question.priority == 2 for question in questions)


def test_shipping_is_not_matched_as_ip():
    """The old substring check classified "shipping" as content (via "ip")."""

    questions = generate_questions(missing=[missing("Shipping address")])

    assert questions[0].category != "Content"


def test_ui_keyword_matches_whole_word_only():
    questions = generate_questions(missing=[missing("UI requirements")])

    assert questions[0].category == "Style"


def test_fields_without_a_keyword_are_not_dropped():
    questions = generate_questions(missing=[missing("Launch party venue")])

    assert len(questions) == 1
    assert questions[0].category == "Other"
    assert "launch party venue" in questions[0].question.lower()


def test_label_is_lowercased_mid_sentence():
    questions = generate_questions(missing=[missing("Budget")])

    assert questions[0].question == "What is the budget?"


def test_ownership_field_is_asked_naturally():
    questions = generate_questions(missing=[missing("Content ownership")])
    question = questions[0].question.lower()

    assert "who owns the content" in question
    assert "content ownership" not in question


def test_question_mentions_the_specific_field():
    questions = generate_questions(missing=[missing("Project deadline")])

    assert "deadline" in questions[0].question.lower()


def test_no_items_produces_no_questions():
    assert generate_questions() == []
