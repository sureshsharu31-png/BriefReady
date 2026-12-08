const test = require("node:test");
const assert = require("node:assert");

const {
    maskSensitiveInfo,
    describeMasking,
    questionPriority,
    buildQuestionsText,
    buildDraftBrief
} = require("../js/core.js");


// ==========================================
// MASKING
// ==========================================

test("masks an email at the end of a sentence", () => {
    const { text, counts } = maskSensitiveInfo("Mail me at me@example.com.");

    assert.strictEqual(text, "Mail me at [EMAIL_1].");
    assert.strictEqual(counts.email, 1);
});

test("masks email and phone with stable numbers", () => {
    const { text, counts } = maskSensitiveInfo(
        "Contact jane@example.com or 9876543210."
    );

    assert.match(text, /\[EMAIL_1\]/);
    assert.match(text, /\[PHONE_1\]/);
    assert.strictEqual(counts.total, 2);
});

test("two phone numbers never reuse a placeholder number", () => {
    const { text } = maskSensitiveInfo(
        "Call +91 9876543210 or 98765 43210 later."
    );

    const numbers = [...text.matchAll(/\[PHONE_(\d+)\]/g)].map(m => m[1]);

    assert.deepStrictEqual(numbers, ["1", "2"]);
});

test("a ten-digit amount is not masked", () => {
    const { text, counts } = maskSensitiveInfo(
        "Budget is 9000000000 for the build."
    );

    assert.match(text, /9000000000/);
    assert.strictEqual(counts.phone, 0);
});

test("describeMasking reports counts in plain words", () => {
    assert.strictEqual(
        describeMasking({ email: 0, phone: 0, upi: 0, total: 0 }),
        "No personal data needed masking."
    );
    assert.match(
        describeMasking({ email: 1, phone: 1, upi: 0, total: 2 }),
        /^2 items masked .*1 email, 1 phone number/
    );
});


// ==========================================
// QUESTIONS
// ==========================================

test("priority is read from the new field and the legacy tier", () => {
    assert.strictEqual(questionPriority({ priority: 1 }), 1);
    assert.strictEqual(questionPriority({ tier: 4 }), 3);
    assert.strictEqual(questionPriority({}), 3);
});

test("email copy numbers every question across groups", () => {
    const questions = [
        { priority: 1, question: "Which database?" },
        { priority: 2, question: "Is it optional?" },
        { priority: 3, question: "What is the budget?" }
    ];

    const text = buildQuestionsText(questions, "email");

    assert.match(text, /^Subject: /);
    assert.match(text, /1\. Which database\?/);
    assert.match(text, /2\. Is it optional\?/);
    assert.match(text, /3\. What is the budget\?/);
});

test("slack copy groups by priority and skips empty groups", () => {
    const text = buildQuestionsText(
        [{ priority: 3, question: "What is the budget?" }],
        "slack"
    );

    assert.match(text, /\*Still missing\*/);
    assert.doesNotMatch(text, /Conflicts to settle first/);
});


// ==========================================
// DRAFT BRIEF
// ==========================================

const SAMPLE = {
    analysis: {
        confirmed: [
            {
                item: "Bakery website",
                source_quote: "I need a bakery site.",
                span: [0, 21]
            }
        ],
        unclear: [
            {
                item: "Online orders",
                source_quote: "Maybe add online orders.",
                span: [22, 46],
                status: "downgraded_hedged",
                risk: "med",
                note: "The client worded this as uncertain or optional."
            }
        ],
        missing: [
            { field: "Budget", status: "To be confirmed", risk: "high" }
        ],
        proposed_blockers: [
            {
                item: "Payment gateway compliance",
                status: "Proposed (Needs Approval)",
                risk: "high",
                reason: "Suggested for this kind of project."
            }
        ],
        excluded: [],
        definition_of_done: [
            { criterion: "Bakery website", status: "Confirmed" },
            { criterion: "Loads in under 2s", status: "Proposed (Needs Approval)" }
        ],
        questions: [{ priority: 3, question: "What is the budget?" }]
    }
};

test("draft brief uses confirmed items and marks gaps", () => {
    const draft = buildDraftBrief(SAMPLE, "1/2/2026");

    assert.match(draft, /Prepared: 1\/2\/2026/);
    assert.match(draft, /CONFIRMED REQUIREMENTS\n- Bakery website/);
    assert.match(draft, /TO BE CONFIRMED\n- Budget - To be confirmed/);
    assert.match(draft, /OPEN ISSUES\n- Online orders - To be confirmed/);
});

test("draft brief never lists unclear items as confirmed", () => {
    const draft = buildDraftBrief(SAMPLE, "1/2/2026");
    const confirmedSection = draft.split("STATED EXCLUSIONS")[0];

    assert.doesNotMatch(confirmedSection, /Online orders/);
});

test("draft brief splits confirmed and proposed done", () => {
    const draft = buildDraftBrief(SAMPLE, "1/2/2026");

    assert.match(
        draft,
        /DEFINITION OF DONE - CONFIRMED\n- Bakery website/
    );
    assert.match(
        draft,
        /DEFINITION OF DONE - PROPOSED \(NEEDS APPROVAL\)\n- Loads in under 2s/
    );
});

test("draft brief labels proposed blockers as unconfirmed", () => {
    const draft = buildDraftBrief(SAMPLE, "1/2/2026");

    assert.match(
        draft,
        /PROPOSED BLOCKERS \(NEEDS APPROVAL\)\n- Payment gateway compliance - proposed, not confirmed/
    );

    const confirmedSection = draft.split("STATED EXCLUSIONS")[0];

    assert.doesNotMatch(confirmedSection, /Payment gateway compliance\n\s*\[/);
});

test("an empty analysis still produces a usable draft", () => {
    const draft = buildDraftBrief({ analysis: {} }, "1/2/2026");

    assert.match(draft, /None yet/);
    assert.match(draft, /Nothing outstanding/);
});
