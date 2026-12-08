// ==========================================
// BRIEFREADY - MAIN APPLICATION
// ==========================================

const MAX_CHARS = 3000;
const SLOW_RESPONSE_MS = 8000;

const requestInput = document.getElementById("projectRequest");
const analyzeButton = document.getElementById("analyzeBtn");
const characterCount = document.getElementById("characterCount");
const statusMessage = document.getElementById("statusMessage");

const resultsSection = document.getElementById("resultsSection");
const originalRequest = document.getElementById("originalRequest");
const maskSummary = document.getElementById("maskSummary");
const resultSummary = document.getElementById("resultSummary");

const draftBrief = document.getElementById("draftBrief");
const draftChecklist = document.getElementById("draftChecklist");
const editedTag = document.getElementById("editedTag");
const copyBriefBtn = document.getElementById("copyBriefBtn");
const resetBriefBtn = document.getElementById("resetBriefBtn");
const copyBriefStatus = document.getElementById("copyBriefStatus");

const questionFormat = document.getElementById("questionFormat");
const copyQuestionsBtn = document.getElementById("copyQuestionsBtn");
const copyQuestionsStatus = document.getElementById("copyQuestionsStatus");

const confirmedResults = document.getElementById("confirmedResults");
const unclearResults = document.getElementById("unclearResults");
const missingResults = document.getElementById("missingResults");
const excludedResults = document.getElementById("excludedResults");
const definitionResults = document.getElementById("definitionResults");
const questionResults = document.getElementById("questionResults");

// State for copy/reset actions.
let generatedDraft = "";
let currentQuestions = [];


// ==========================================
// SAMPLE REQUESTS
// ==========================================

const SAMPLES = {
    attendance:
        "Build a student attendance website using Python. Students should log in " +
        "and see their own attendance. Teachers need a weekly report they can " +
        "export. Maybe add payment integration later. It must use MySQL. " +
        "Complete it no later than 30 days from now.",

    bakery:
        "I need a simple website for my bakery. It should look modern and be " +
        "user-friendly. Show the menu and opening hours. Customers should be able " +
        "to message us on WhatsApp to order. One page only please, and we do not " +
        "want online payments.",

    tasks:
        "We need an internal task tracker for our 6-person team. Users log in, " +
        "assign tasks to each other, and see a dashboard of overdue work. It must " +
        "use PostgreSQL. It should load quickly. We don't need a mobile app. " +
        "Budget is limited."
};


// ==========================================
// LOCAL PII MASKING (numbered placeholders)
// ==========================================

const EMAIL_PATTERN =
    /\b[A-Z0-9._%+-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)*\.[A-Z]{2,}\b/gi;

const UPI_PATTERN = /\b[A-Z0-9._-]{2,}@[A-Z][A-Z0-9]{1,}\b/gi;

const PHONE_PREFIXED_PATTERN = /(?<!\d)(?:\+|00)?91[\s-]?\d{10}(?!\d)/g;

const PHONE_GROUPED_PATTERN = /(?<!\d)[6-9]\d{4}[\s-]\d{5}(?!\d)/g;

const BARE_MOBILE_PATTERN = /(?<!\d)[6-9]\d{9}(?!\d)/g;

const CURRENCY_CONTEXT =
    /(?:₹|\brs\.?|\binr|\$|\busd|\beur|\bamount|\bbudget|\bcost|\bprice|\btotal|\bsalary|\bworth)\s*$/i;

function replaceNumbered(text, pattern, template) {
    let count = 0;

    const replaced = text.replace(pattern, () => {
        count += 1;
        return template.replace("{n}", String(count));
    });

    return { text: replaced, count };
}

function maskSensitiveInfo(text) {
    let masked = text;
    let counts = { email: 0, phone: 0, upi: 0 };

    const email = replaceNumbered(masked, EMAIL_PATTERN, "[EMAIL_{n}]");
    masked = email.text;
    counts.email = email.count;

    const upi = replaceNumbered(masked, UPI_PATTERN, "[UPI_{n}]");
    masked = upi.text;
    counts.upi = upi.count;

    const prefix = replaceNumbered(
        masked, PHONE_PREFIXED_PATTERN, "[PHONE_{n}]"
    );
    masked = prefix.text;
    counts.phone += prefix.count;

    const grouped = replaceNumbered(
        masked, PHONE_GROUPED_PATTERN, "[PHONE_{n}]"
    );
    masked = grouped.text;
    counts.phone += grouped.count;

    let bareCount = counts.phone;

    masked = masked.replace(BARE_MOBILE_PATTERN, (match, offset, whole) => {
        const before = whole.slice(Math.max(0, offset - 24), offset);

        // A ten-digit amount is money, not a phone number.
        if (CURRENCY_CONTEXT.test(before)) {
            return match;
        }

        bareCount += 1;
        return `[PHONE_${bareCount}]`;
    });

    counts.phone = bareCount;
    counts.total = counts.email + counts.upi + counts.phone;

    return { text: masked, counts };
}

function describeMasking(counts) {
    if (!counts || !counts.total) {
        return "No personal data needed masking.";
    }

    const parts = [];

    if (counts.email) parts.push(`${counts.email} email`);
    if (counts.phone) parts.push(`${counts.phone} phone number`);
    if (counts.upi) parts.push(`${counts.upi} UPI ID`);

    const label = counts.total === 1 ? "item" : "items";

    return `${counts.total} ${label} masked before analysis (${parts.join(", ")}).`
        + " Placeholders keep their numbers so you can match them up.";
}


// ==========================================
// CHARACTER COUNTER
// ==========================================

function updateCharacterCount() {
    characterCount.textContent =
        `${requestInput.value.length} / ${MAX_CHARS} characters`;
}

requestInput.addEventListener("input", updateCharacterCount);
updateCharacterCount();


// ==========================================
// SAFE ELEMENT CREATION
// ==========================================

function createElement(tag, className, text) {
    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    if (text !== undefined && text !== null) {
        element.textContent = String(text);
    }

    return element;
}

function showEmptyMessage(container, message) {
    container.replaceChildren(
        createElement("p", "empty-result", message)
    );
}

function addBadge(card, label, variant) {
    card.appendChild(
        createElement("span", `badge ${variant || ""}`.trim(), label)
    );
}

const STATUS_LABELS = {
    conflict: ["Conflict", "badge-conflict"],
    unverified: ["Unverified", "badge-unverified"],
    downgraded_hedged: ["Unclear: hedged", "badge-unclear"],
    downgraded_vague: ["Unclear: vague", "badge-unclear"],
    guard_disagreement: ["Needs confirmation", "badge-conflict"],
    negated_fragment: ["Rejected wording", "badge-unclear"]
};

function riskBadge(card, risk) {
    const label = (risk || "med").toUpperCase();
    const variant = label === "HIGH"
        ? "badge-risk-high"
        : label === "LOW"
            ? "badge-risk-low"
            : "badge-risk-med";

    addBadge(card, `Risk ${label}`, variant);
}


// ==========================================
// ORIGINAL REQUEST WITH EVIDENCE
// ==========================================

function displayOriginalRequest(request, analysis) {
    originalRequest.replaceChildren();

    const confirmed = analysis.confirmed || [];
    const unclear = analysis.unclear || [];

    const evidence = [
        ...confirmed.map(item => ({ ...item, type: "confirmed-evidence" })),
        ...unclear.map(item => ({ ...item, type: "unclear-evidence" }))
    ]
        .filter(item =>
            Array.isArray(item.span)
            && item.span.length === 2
            && Number.isInteger(item.span[0])
            && Number.isInteger(item.span[1])
            && item.span[0] >= 0
            && item.span[1] > item.span[0]
            && item.span[1] <= request.length
        )
        .map(item => ({
            start: item.span[0],
            end: item.span[1],
            type: item.type
        }))
        .sort((a, b) => a.start - b.start);

    let position = 0;

    evidence.forEach(span => {
        if (span.start < position) {
            return;
        }

        originalRequest.appendChild(
            document.createTextNode(request.slice(position, span.start))
        );

        const mark = createElement(
            "mark",
            span.type,
            request.slice(span.start, span.end)
        );

        mark.dataset.start = String(span.start);
        mark.dataset.end = String(span.end);

        originalRequest.appendChild(mark);

        position = span.end;
    });

    originalRequest.appendChild(
        document.createTextNode(request.slice(position))
    );
}


// ==========================================
// CLICK-TO-HIGHLIGHT
// ==========================================

let activeMark = null;

function focusEvidence(start, end) {
    if (!Number.isInteger(start) || !Number.isInteger(end)) {
        return;
    }

    const marks = originalRequest.querySelectorAll("mark");

    const target = Array.from(marks).find(
        mark => Number(mark.dataset.start) === start
            && Number(mark.dataset.end) === end
    );

    if (!target) {
        return;
    }

    if (activeMark) {
        activeMark.classList.remove("mark-active");
    }

    activeMark = target;
    target.classList.add("mark-active");

    target.scrollIntoView({ behavior: "smooth", block: "center" });
}

function makeEvidenceClickable(card, span) {
    if (!Array.isArray(span) || span.length !== 2 || span[1] <= span[0]) {
        return;
    }

    card.classList.add("result-item-clickable");
    card.tabIndex = 0;
    card.setAttribute("role", "button");
    card.setAttribute(
        "aria-label",
        "Show this evidence in the client request"
    );

    const activate = () => focusEvidence(span[0], span[1]);

    card.addEventListener("click", activate);
    card.addEventListener("keydown", event => {
        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            activate();
        }
    });
}


// ==========================================
// CONFIRMED REQUIREMENTS
// ==========================================

function displayConfirmed(items) {
    confirmedResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            confirmedResults,
            "No confirmed requirements. Nothing in the request could be matched to its own wording."
        );
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(createElement("p", "", item.item));
        card.appendChild(
            createElement("small", "", `Evidence: "${item.source_quote}"`)
        );

        addBadge(card, "Confirmed", "badge-confirmed");

        makeEvidenceClickable(card, item.span);

        confirmedResults.appendChild(card);
    });
}


// ==========================================
// UNCLEAR REQUIREMENTS
// ==========================================

function displayUnclear(items) {
    unclearResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(unclearResults, "Nothing unclear was found.");
        return;
    }

    const order = ["conflict", "guard_disagreement", "unverified"];

    const rank = status => {
        const index = order.indexOf(status);
        return index === -1 ? order.length : index;
    };

    const sorted = [...items].sort(
        (a, b) => rank(a.status) - rank(b.status)
    );

    sorted.forEach(item => {
        const card = createElement("div", "result-item");

        if (item.status === "conflict") {
            card.classList.add("conflict-result-item");
        }

        card.appendChild(createElement("p", "", item.item));
        card.appendChild(
            createElement("small", "", `Evidence: "${item.source_quote}"`)
        );

        if (item.note) {
            card.appendChild(createElement("small", "item-note", item.note));
        }

        const label = STATUS_LABELS[item.status];

        addBadge(
            card,
            label ? label[0] : "Unclear",
            label ? label[1] : "badge-unclear"
        );

        riskBadge(card, item.risk);

        makeEvidenceClickable(card, item.span);

        unclearResults.appendChild(card);
    });
}


// ==========================================
// MISSING INFORMATION
// ==========================================

function displayMissing(items) {
    missingResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(missingResults, "Nothing important looks missing.");
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(createElement("p", "", item.field));
        card.appendChild(
            createElement("small", "", `Status: ${item.status}`)
        );

        riskBadge(card, item.risk);

        missingResults.appendChild(card);
    });
}


// ==========================================
// CLIENT-STATED EXCLUSIONS
// ==========================================

function displayExcluded(items) {
    excludedResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            excludedResults,
            "The client has not ruled anything out in so many words."
        );
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(createElement("p", "", item.item));
        card.appendChild(
            createElement("small", "", `Client said: "${item.source_quote}"`)
        );
        card.appendChild(
            createElement(
                "small",
                "item-note",
                "Still confirm this with the client before treating it as out of scope."
            )
        );

        excludedResults.appendChild(card);
    });
}


// ==========================================
// DEFINITION OF DONE (confirmed vs proposed)
// ==========================================

function displayDefinitionOfDone(items) {
    definitionResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            definitionResults,
            "No completion criteria yet. Ask the client what 'finished' means."
        );
        return;
    }

    const groups = [
        {
            title: "Confirmed",
            hint: "Taken from confirmed requirements.",
            status: "Confirmed",
            variant: "badge-confirmed"
        },
        {
            title: "Proposed (needs approval)",
            hint: "Suggestions from the AI. Not agreed yet.",
            status: "Proposed (Needs Approval)",
            variant: "badge-proposed"
        }
    ];

    groups.forEach(group => {
        const groupItems = items.filter(item => item.status === group.status);

        if (!groupItems.length) {
            return;
        }

        const wrapper = createElement("div", "dod-group");

        wrapper.appendChild(
            createElement("h4", "dod-group-title", group.title)
        );
        wrapper.appendChild(
            createElement("p", "dod-group-hint", group.hint)
        );

        groupItems.forEach(item => {
            const card = createElement("div", "result-item");
            card.appendChild(createElement("p", "", item.criterion));
            addBadge(card, group.title, group.variant);
            wrapper.appendChild(card);
        });

        definitionResults.appendChild(wrapper);
    });
}


// ==========================================
// CLIENT QUESTIONS
// ==========================================

const PRIORITY_GROUPS = [
    { priority: 1, title: "Conflicts to settle first" },
    { priority: 2, title: "Needs clarification" },
    { priority: 3, title: "Still missing" }
];

function displayQuestions(items) {
    questionResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            questionResults,
            "No questions to ask. That usually means the request needs more detail."
        );
        return;
    }

    PRIORITY_GROUPS.forEach(group => {
        const groupItems = items.filter(
            item => item.priority === group.priority
        );

        if (!groupItems.length) {
            return;
        }

        const wrapper = createElement("div", "question-group");

        wrapper.appendChild(
            createElement("h4", "question-group-title", group.title)
        );

        groupItems.forEach(item => {
            const card = createElement("div", "result-item");

            card.appendChild(createElement("p", "", item.question));

            if (item.reason) {
                card.appendChild(
                    createElement("small", "item-note", item.reason)
                );
            }

            addBadge(card, item.category, "badge-category");

            wrapper.appendChild(card);
        });

        questionResults.appendChild(wrapper);
    });
}


// ==========================================
// DRAFT BRIEF
// ==========================================

function section(lines, title, entries, emptyText) {
    lines.push(title);

    if (entries.length) {
        entries.forEach(entry => lines.push(`- ${entry}`));
    } else {
        lines.push(`- ${emptyText}`);
    }

    lines.push("");
}

function buildDraftBrief(data) {
    const analysis = data.analysis || {};

    const confirmed = analysis.confirmed || [];
    const unclear = analysis.unclear || [];
    const missing = analysis.missing || [];
    const excluded = analysis.excluded || [];

    const done = analysis.definition_of_done || [];
    const questions = analysis.questions || [];

    const confirmedDone = done
        .filter(item => item.status === "Confirmed")
        .map(item => item.criterion);

    const proposedDone = done
        .filter(item => item.status !== "Confirmed")
        .map(item => item.criterion);

    const lines = [];

    lines.push("DRAFT BRIEF (human review required)");
    lines.push(`Prepared: ${new Date().toLocaleDateString()}`);
    lines.push("");

    section(
        lines,
        "CONFIRMED REQUIREMENTS",
        confirmed.map(item => `${item.item}  [evidence: "${item.source_quote}"]`),
        "None yet. Nothing in the request could be confirmed."
    );

    section(
        lines,
        "STATED EXCLUSIONS (CONFIRM WITH CLIENT)",
        excluded.map(item => item.item),
        "None stated."
    );

    section(
        lines,
        "TO BE CONFIRMED",
        missing.map(item => `${item.field} - To be confirmed`),
        "Nothing outstanding."
    );

    if (unclear.length) {
        lines.push("OPEN ISSUES");
        unclear.forEach(item => {
            const note = item.note ? ` (${item.note})` : "";
            lines.push(`- ${item.item} - To be confirmed${note}`);
        });
        lines.push("");
    }

    section(
        lines,
        "DEFINITION OF DONE - CONFIRMED",
        confirmedDone,
        "None yet."
    );

    section(
        lines,
        "DEFINITION OF DONE - PROPOSED (NEEDS APPROVAL)",
        proposedDone,
        "None proposed."
    );

    if (questions.length) {
        lines.push("OPEN QUESTIONS");
        questions.forEach((item, index) => {
            lines.push(`${index + 1}. ${item.question}`);
        });
        lines.push("");
    }

    lines.push("This draft was generated from the client request and must be reviewed by a person.");

    return lines.join("\n");
}

function renderChecklist(data) {
    draftChecklist.replaceChildren();

    const analysis = data.analysis || {};
    const confirmed = analysis.confirmed || [];
    const missing = analysis.missing || [];

    if (!confirmed.length && !missing.length) {
        draftChecklist.appendChild(
            createElement(
                "p",
                "empty-result",
                "Nothing to check yet."
            )
        );
        return;
    }

    confirmed.forEach(item => {
        const row = createElement("label", "check-item");

        const box = document.createElement("input");
        box.type = "checkbox";

        row.appendChild(box);
        row.appendChild(createElement("span", "", item.item));

        draftChecklist.appendChild(row);
    });

    missing.forEach(item => {
        const row = createElement("div", "check-item check-item-tbc");

        row.appendChild(
            createElement("span", "tbc-label", item.field)
        );
        row.appendChild(
            createElement("span", "tbc-value", "To be confirmed")
        );

        draftChecklist.appendChild(row);
    });
}


// ==========================================
// CLIPBOARD
// ==========================================

async function copyText(text) {
    try {
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(text);
            return true;
        }
    } catch (error) {
        // Fall through to the legacy path.
    }

    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.top = "-1000px";
    area.style.opacity = "0";

    document.body.appendChild(area);
    area.select();

    let copied = false;

    try {
        copied = document.execCommand("copy");
    } catch (error) {
        copied = false;
    }

    area.remove();

    return copied;
}

async function handleCopyBrief() {
    const text = draftBrief.value.trim();

    if (!text) {
        copyBriefStatus.textContent = "Nothing to copy yet.";
        return;
    }

    const copied = await copyText(draftBrief.value);

    copyBriefStatus.textContent = copied
        ? "Brief copied to clipboard."
        : "Copy failed. Select the text and copy it manually.";
}


// ==========================================
// COPY QUESTIONS (WhatsApp / Slack / email)
// ==========================================

function buildQuestionsText(format) {
    const groups = PRIORITY_GROUPS
        .map(group => ({
            ...group,
            items: currentQuestions.filter(
                item => item.priority === group.priority
            )
        }))
        .filter(group => group.items.length);

    let counter = 0;

    if (format === "email") {
        const lines = [
            "Subject: A few questions about the project brief",
            "",
            "Hi,",
            "",
            "Before we finalise the scope, could you help with the points below?",
            ""
        ];

        groups.forEach(group => {
            lines.push(group.title.toUpperCase());
            group.items.forEach(item => {
                counter += 1;
                lines.push(`${counter}. ${item.question}`);
            });
            lines.push("");
        });

        lines.push("Thanks,");
        lines.push("[Your name]");

        return lines.join("\n");
    }

    if (format === "slack") {
        const lines = ["*Brief questions before we start*", ""];

        groups.forEach(group => {
            lines.push(`*${group.title}*`);
            group.items.forEach(item => {
                counter += 1;
                lines.push(`${counter}. ${item.question}`);
            });
            lines.push("");
        });

        return lines.join("\n").trim();
    }

    // WhatsApp: short lines, no markdown headers.
    const lines = ["Hi! A few questions about the brief:", ""];

    groups.forEach(group => {
        lines.push(`*${group.title}*`);
        group.items.forEach(item => {
            counter += 1;
            lines.push(`${counter}. ${item.question}`);
        });
        lines.push("");
    });

    lines.push("Thanks!");

    return lines.join("\n");
}

async function handleCopyQuestions() {
    if (!currentQuestions.length) {
        copyQuestionsStatus.textContent = "No questions to copy.";
        return;
    }

    const format = questionFormat.value;
    const text = buildQuestionsText(format);
    const copied = await copyText(text);

    copyQuestionsStatus.textContent = copied
        ? `Copied ${currentQuestions.length} question(s) for ${format}.`
        : "Copy failed. Select the text and copy it manually.";
}


// ==========================================
// DISPLAY ALL ANALYSIS RESULTS
// ==========================================

function displayAnalysis(data) {
    const analysis = data.analysis || {};

    const confirmed = analysis.confirmed || [];
    const unclear = analysis.unclear || [];
    const missing = analysis.missing || [];
    const excluded = analysis.excluded || [];
    const definition = analysis.definition_of_done || [];
    const questions = analysis.questions || [];

    const request = typeof data.original_request === "string"
        ? data.original_request
        : requestInput.value;

    const masking = data.masking || analysis.masking || {};

    maskSummary.textContent = describeMasking(masking);

    displayOriginalRequest(request, { confirmed, unclear });
    displayConfirmed(confirmed);
    displayUnclear(unclear);
    displayMissing(missing);
    displayExcluded(excluded);
    displayDefinitionOfDone(definition);
    displayQuestions(questions);

    currentQuestions = questions;

    generatedDraft = buildDraftBrief(data);
    draftBrief.value = generatedDraft;
    editedTag.hidden = true;

    renderChecklist(data);

    resultSummary.textContent = [
        `${confirmed.length} confirmed`,
        `${unclear.length} unclear`,
        `${missing.length} missing`,
        `${excluded.length} exclusion${excluded.length === 1 ? "" : "s"}`,
        `${questions.length} question${questions.length === 1 ? "" : "s"}`
    ].join(" \u00b7 ");

    resultsSection.hidden = false;

    resultsSection.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });

    resultsSection.focus({ preventScroll: true });
}


// ==========================================
// ANALYZE BUTTON
// ==========================================

let slowTimer = null;

function startSlowNotice() {
    slowTimer = setTimeout(() => {
        statusMessage.textContent =
            "Still working. The server may be waking up, which can take up to "
            + "a minute on a cold start.";
    }, SLOW_RESPONSE_MS);
}

function stopSlowNotice() {
    if (slowTimer) {
        clearTimeout(slowTimer);
        slowTimer = null;
    }
}

async function handleAnalysis() {
    const projectRequest = requestInput.value.trim();

    if (!projectRequest) {
        statusMessage.textContent =
            "Please enter your project description first.";
        requestInput.focus();
        return;
    }

    analyzeButton.disabled = true;
    analyzeButton.querySelector("span").textContent = "Analyzing...";

    resultsSection.hidden = true;
    statusMessage.classList.remove("status-error");
    statusMessage.textContent = "Sending the request for analysis...";

    startSlowNotice();

    try {
        const { text: maskedRequest, counts } =
            maskSensitiveInfo(projectRequest);

        const response = await analyzeProjectRequest(maskedRequest);

        displayAnalysis(response);

        const serverMasked = response.masking ? response.masking.total : 0;
        const totalMasked = Math.max(counts.total, serverMasked);

        statusMessage.textContent = totalMasked
            ? `Analysis complete. ${describeMasking({ ...counts, total: totalMasked })}`
            : "Analysis complete. Review the draft before sending it anywhere.";

    } catch (error) {
        statusMessage.textContent = error.message;
        statusMessage.classList.add("status-error");
        console.error("BriefReady error:", error);
    } finally {
        stopSlowNotice();
        analyzeButton.disabled = false;
        analyzeButton.querySelector("span").textContent = "Analyze Request";
    }
}


// ==========================================
// EVENT LISTENERS
// ==========================================

analyzeButton.addEventListener("click", handleAnalysis);

draftBrief.addEventListener("input", () => {
    editedTag.hidden = draftBrief.value === generatedDraft;
});

copyBriefBtn.addEventListener("click", handleCopyBrief);

resetBriefBtn.addEventListener("click", () => {
    draftBrief.value = generatedDraft;
    editedTag.hidden = true;
    copyBriefStatus.textContent = "Restored the generated draft.";
});

copyQuestionsBtn.addEventListener("click", handleCopyQuestions);

document.querySelectorAll(".sample-chip").forEach(chip => {
    chip.addEventListener("click", () => {
        const sample = SAMPLES[chip.dataset.sample];

        if (!sample) {
            return;
        }

        requestInput.value = sample;
        updateCharacterCount();
        handleAnalysis();
    });
});
