import pytest

from schemas import ExtractedRequirement, GeminiExtraction
from verifier import find_quote_span, verify_extraction


# ==========================================
# HELPERS
# ==========================================

def requirement(item, quote, kind="requirement"):
    return ExtractedRequirement(item=item, source_quote=quote, kind=kind)


def run(text, requirements, missing=None, dod=None, blockers=None):
    return verify_extraction(
        text,
        GeminiExtraction(
            requirements=requirements,
            missing=missing or [],
            proposed_dod=dod or [],
            proposed_blockers=blockers or [],
        ),
    )


def utf16_slice(text, span):
    """Read a span the way JavaScript String.slice would."""

    encoded = text.encode("utf-16-le")

    return encoded[span[0] * 2 : span[1] * 2].decode("utf-16-le")


def statuses(items):
    return [item.status for item in items]


# ==========================================
# EVIDENCE
# ==========================================

def test_fabricated_quote_is_not_confirmed():
    result = run(
        "Build a student attendance website using Python.",
        [requirement("Use blockchain", "The site must use blockchain")],
    )

    assert result.confirmed == []
    assert statuses(result.unclear) == ["unverified"]


def test_fabricated_exclusion_does_not_become_an_exclusion():
    """The old verifier let any item labelled 'excluded' through unverified."""

    result = run(
        "Build a student attendance website.",
        [
            requirement(
                "Blockchain payments",
                "We do not want blockchain payments",
                kind="excluded",
            )
        ],
    )

    assert result.excluded == []
    assert statuses(result.unclear) == ["unverified"]


def test_real_exclusion_is_kept():
    result = run(
        "Build a site. Do not include social login.",
        [
            requirement(
                "Social login", "Do not include social login", kind="excluded"
            )
        ],
    )

    assert len(result.excluded) == 1
    assert result.unclear == []


def test_quote_matching_ignores_case_and_quote_style():
    text = "Build a \u201cSmart\u201d dashboard now."
    span = find_quote_span(text, 'build a "smart" dashboard')

    assert span is not None
    # The matched quote keeps the original curly quotes and capitalisation.
    assert utf16_slice(text, span) == "Build a \u201cSmart\u201d dashboard"


def test_repeated_phrase_uses_the_first_match():
    text = "Build a login page. Later we may redesign the login page."

    span = find_quote_span(text, "login page")

    assert span is not None
    assert span[0] == 8


def test_emoji_offsets_are_utf16_code_units():
    text = "Build \U0001f680 attendance app now"
    span = find_quote_span(text, "attendance app")

    assert span is not None
    assert utf16_slice(text, span) == "attendance app"
    # A code point offset would slice the surrogate pair in half.
    assert span[0] == len("Build \U0001f680 ".encode("utf-16-le")) // 2


def test_span_is_missing_for_absent_text():
    assert find_quote_span("Build a site", "a mobile app") is None


def test_repeated_phrase_uses_the_matching_context():
    text = "Build a login page. Later we may redesign the login page with SSO."

    span = find_quote_span(text, "login page", "SSO login page redesign")

    assert span is not None
    assert utf16_slice(text, span) == "login page"
    # The second mention is the one near the SSO context.
    assert span[0] > 20


# ==========================================
# DEMOTIONS
# ==========================================

def test_vague_wording_is_never_confirmed():
    result = run(
        "Build a modern dashboard that is user-friendly.",
        [
            requirement(
                "Modern dashboard",
                "Build a modern dashboard",
            )
        ],
    )

    assert result.confirmed == []
    assert statuses(result.unclear) == ["downgraded_vague"]
    assert "modern" in result.unclear[0].vague_terms


def test_hedged_wording_is_demoted():
    result = run(
        "I might want a payment gateway.",
        [requirement("Payment gateway", "I might want a payment gateway")],
    )

    assert result.confirmed == []
    assert statuses(result.unclear) == ["downgraded_hedged"]


def test_deferred_requirement_is_not_confirmed():
    """"We can add it later" is not scope for this delivery."""

    text = "Add a blog later."
    result = run(text, [requirement("Blog", text)])

    assert result.confirmed == []
    assert statuses(result.unclear) == ["downgraded_hedged"]


@pytest.mark.parametrize(
    "quote",
    [
        "Add analytics in phase 2",
        "Payments after launch",
        "A portal is a future release",
    ],
)
def test_deferral_phrasings_are_never_confirmed(quote):
    result = run(quote + ".", [requirement("Deferred feature", quote)])

    assert result.confirmed == []
    assert statuses(result.unclear) == ["downgraded_hedged"]


def test_clear_requirement_is_confirmed():
    text = "The site must include student login."
    result = run(text, [requirement("Student login", text)])

    assert len(result.confirmed) == 1
    assert result.confirmed[0].span is not None


def test_deadline_is_not_demoted_as_an_exclusion():
    text = "Complete it no later than 30 days from now."
    result = run(text, [requirement("30 day deadline", text)])

    assert result.excluded == []
    assert len(result.confirmed) == 1


# ==========================================
# GUARD / MODEL DISAGREEMENTS
# ==========================================

def test_requirement_that_the_text_rejects_becomes_unclear():
    text = "Do not include social login."
    result = run(text, [requirement("Social login", text)])

    assert result.confirmed == []
    assert result.excluded == []
    assert statuses(result.unclear) == ["guard_disagreement"]


def test_exclusion_the_text_does_not_support_becomes_unclear():
    text = "Social login would be nice to have."
    result = run(
        text, [requirement("Social login", text, kind="excluded")]
    )

    assert result.excluded == []
    assert statuses(result.unclear) == ["downgraded_hedged"]


def test_exclusion_without_negation_becomes_unclear():
    text = "Social login is handled by the client."
    result = run(
        text, [requirement("Social login", text, kind="excluded")]
    )

    assert result.excluded == []
    assert statuses(result.unclear) == ["guard_disagreement"]


def test_comma_not_keeps_the_accepted_part():
    text = "Use Tailwind for styling, not Bootstrap."
    result = run(
        text,
        [
            requirement("Use Tailwind", text),
            requirement("Use Bootstrap", text),
        ],
    )

    confirmed_items = [item.item for item in result.confirmed]

    assert confirmed_items == ["Use Tailwind"]
    assert statuses(result.unclear) == ["negated_fragment"]


# ==========================================
# CONFLICTS
# ==========================================

def test_database_conflict_is_detected():
    text = (
        "The application must use MySQL. "
        "The application must use PostgreSQL."
    )

    result = run(
        text,
        [
            requirement("Use MySQL", "The application must use MySQL"),
            requirement(
                "Use PostgreSQL", "The application must use PostgreSQL"
            ),
        ],
    )

    assert result.confirmed == []
    assert statuses(result.unclear) == ["conflict", "conflict"]


def test_one_page_versus_multi_page_conflict():
    text = "The site must be one page. The site must be a multi page site."

    result = run(
        text,
        [
            requirement("One page", "The site must be one page"),
            requirement("Multi page", "The site must be a multi page site"),
        ],
    )

    assert statuses(result.unclear) == ["conflict", "conflict"]
    assert "number of pages" in result.unclear[0].note


def test_single_page_versus_separate_shop_page_conflict():
    text = (
        "The site must be a single page. "
        "Add a separate shop page for ordering."
    )

    result = run(
        text,
        [
            requirement("One page", "The site must be a single page"),
            requirement("Shop page", "Add a separate shop page for ordering"),
        ],
    )

    assert statuses(result.unclear) == ["conflict", "conflict"]


def test_mobile_app_versus_web_only_conflict():
    text = "We need a mobile app. It should be a web only build."

    result = run(
        text,
        [
            requirement("Mobile app", "We need a mobile app"),
            requirement("Web only", "It should be a web only build"),
        ],
    )

    assert statuses(result.unclear) == ["conflict", "conflict"]


def test_negated_statement_is_not_compared_for_conflicts():
    text = "We do not need a mobile app. The site must be a web only build."

    result = run(
        text,
        [
            requirement("Mobile app", "We do not need a mobile app"),
            requirement("Web only", "The site must be a web only build"),
        ],
    )

    assert statuses(result.unclear) == ["guard_disagreement"]


def test_exclusions_are_not_compared_against_requirements():
    """ "Do not use MySQL" plus "use PostgreSQL" is agreement, not conflict."""

    text = "Do not use MySQL. Use PostgreSQL instead."

    result = run(
        text,
        [
            requirement(
                "MySQL", "Do not use MySQL", kind="excluded"
            ),
            requirement(
                "PostgreSQL", "Use PostgreSQL instead"
            ),
        ],
    )

    assert len(result.excluded) == 1
    assert [item.item for item in result.confirmed] == ["PostgreSQL"]
    assert result.unclear == []


def test_same_option_twice_is_not_a_conflict():
    text = "Use PostgreSQL. The database must be PostgreSQL."

    result = run(
        text,
        [
            requirement("PostgreSQL", "Use PostgreSQL"),
            requirement(
                "PostgreSQL database", "The database must be PostgreSQL"
            ),
        ],
    )

    assert len(result.confirmed) == 2


# ==========================================
# MISSING / DOD / QUESTIONS
# ==========================================

def test_missing_fields_are_deduplicated_and_risky_first():
    result = run(
        "Build a site.",
        [],
        missing=["Project deadline", "project deadline", "Visual style"],
    )

    assert len(result.missing) == 2
    assert result.missing[0].risk == "high"
    assert all(item.status == "To be confirmed" for item in result.missing)


def test_proposed_blockers_stay_unconfirmed_scope():
    """Round 1: non-web fallback blockers are Proposed, never Confirmed."""

    result = run(
        "Build an event registration platform.",
        [],
        blockers=["Payment gateway compliance", "Venue wifi capacity"],
    )

    assert [item.item for item in result.proposed_blockers] == [
        "Payment gateway compliance",
        "Venue wifi capacity",
    ]
    assert all(
        item.status == "Proposed (Needs Approval)"
        for item in result.proposed_blockers
    )
    assert result.confirmed == []


def test_proposed_blocker_cannot_be_supplied_with_another_status():
    """The status is schema-owned; the model cannot choose it."""

    import pytest
    from schemas import ProposedBlocker

    blocker = ProposedBlocker(item="Hardware")

    assert blocker.status == "Proposed (Needs Approval)"
    with pytest.raises(Exception):
        ProposedBlocker(item="Hardware", status="Confirmed")


def test_curated_blockers_fill_in_when_the_model_suggests_none():
    """Explainable domain rules, not just whatever the model thought of."""

    result = run(
        "We need a wedding event booking site that sells tickets online.",
        [],
    )

    assert result.proposed_blockers
    assert all(
        item.status == "Proposed (Needs Approval)"
        for item in result.proposed_blockers
    )
    assert all(
        "Common blocker for" in item.reason
        for item in result.proposed_blockers
    )
    assert all(
        "event or booking" in item.reason
        for item in result.proposed_blockers
    )
    assert result.confirmed == []


def test_curated_blockers_do_not_fire_for_a_plain_website():
    result = run("Build a bakery website with a menu page.", [])

    assert result.proposed_blockers == []


def test_model_blockers_take_precedence_over_curated_ones():
    result = run(
        "We need a wedding event booking site.",
        [],
        blockers=["On-site staff training"],
    )

    assert [item.item for item in result.proposed_blockers] == [
        "On-site staff training"
    ]


def test_curated_blockers_are_capped_and_never_confirmed():
    result = run("Build an online store with a cart and checkout.", [])

    assert len(result.proposed_blockers) == 4
    assert result.confirmed == []


def test_proposed_blockers_are_deduplicated_against_missing():
    result = run(
        "Build an event registration platform.",
        [],
        missing=["Payment gateway compliance"],
        blockers=["payment gateway compliance", "On-site training"],
    )

    assert [item.field for item in result.missing] == [
        "Payment gateway compliance"
    ]
    assert [item.item for item in result.proposed_blockers] == [
        "On-site training"
    ]


def test_proposed_blockers_are_capped_and_cleaned():
    result = run(
        "Build an event platform.",
        [],
        blockers=[
            "  Venue wifi  ",
            "",
            "Hardware",
            "Staffing",
            "Licensing",
            "Parking",
            "Extra item",
        ],
    )

    assert [item.item for item in result.proposed_blockers] == [
        "Venue wifi",
        "Hardware",
        "Staffing",
        "Licensing",
    ]


def test_definition_of_done_is_split_into_confirmed_and_proposed():
    result = run(
        "The site must include student login.",
        [requirement("Student login", "The site must include student login")],
        dod=["All pages pass accessibility checks"],
    )

    confirmed_dod = [
        item
        for item in result.definition_of_done
        if item.status == "Confirmed"
    ]
    proposed_dod = [
        item
        for item in result.definition_of_done
        if item.status == "Proposed (Needs Approval)"
    ]

    assert len(confirmed_dod) == 1
    assert len(proposed_dod) == 1


def test_questions_cover_every_unresolved_item():
    text = "I might want a payment gateway."
    result = run(
        text,
        [requirement("Payment gateway", text)],
        missing=["Project deadline"],
    )

    assert len(result.questions) == 2
    assert result.questions[0].priority == 2
    assert result.questions[1].priority == 3


def test_missing_field_the_request_answers_is_dropped():
    """The model must not invent a gap the client already filled."""

    result = run(
        "The budget is limited to Rs 50000.",
        [],
        missing=["Budget and cost constraints", "Launch party venue"],
    )

    fields = [item.field for item in result.missing]

    assert "Budget and cost constraints" not in fields
    assert "Launch party venue" in fields


def test_budget_question_survives_when_only_the_word_is_mentioned():
    """"The budget is limited" says nothing about the amount."""

    result = run(
        "The budget is limited.",
        [],
        missing=["Budget and cost constraints"],
    )

    assert [item.field for item in result.missing] == [
        "Budget and cost constraints"
    ]


def test_deadline_is_not_missing_when_a_duration_is_stated():
    result = run(
        "Complete it no later than 30 days from now.",
        [],
        missing=["Project deadline and timeline", "Budget"],
    )

    fields = [item.field for item in result.missing]

    assert "Project deadline and timeline" not in fields
    assert "Budget" in fields


def test_contradiction_inside_one_sentence_is_detected():
    """Two engines named in the same quote are still a conflict."""

    text = "Use MySQL and PostgreSQL for the database."

    result = run(text, [requirement("Use MySQL and PostgreSQL", text)])

    assert result.confirmed == []
    assert statuses(result.unclear) == ["conflict"]
    assert "this sentence" in result.unclear[0].note.lower()
    assert "mysql" in result.unclear[0].note.lower()
