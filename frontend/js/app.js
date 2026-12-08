
// ==========================================
// BRIEFREADY - MAIN APPLICATION
// ==========================================

const requestInput = document.getElementById("projectRequest");
const analyzeButton = document.getElementById("analyzeBtn");
const characterCount = document.getElementById("characterCount");
const statusMessage = document.getElementById("statusMessage");

const resultsSection = document.getElementById("resultsSection");
const originalRequest = document.getElementById("originalRequest");

// Result containers
const confirmedResults = document.getElementById("confirmedResults");
const unclearResults = document.getElementById("unclearResults");
const missingResults = document.getElementById("missingResults");
const excludedResults = document.getElementById("excludedResults");
const definitionResults = document.getElementById("definitionResults");
const questionResults = document.getElementById("questionResults");


// ==========================================
// LOCAL PII MASKING
// ==========================================

function maskSensitiveInfo(text) {
    let maskedText = text;

    // Mask email addresses
    maskedText = maskedText.replace(
        /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi,
        "[EMAIL REDACTED]"
    );

    // Mask Indian mobile numbers
    maskedText = maskedText.replace(
        /(?<!\d)(?:\+?91[\s-]?)?[6-9]\d(?:[\s-]?\d){8}(?!\d)/g,
        "[PHONE REDACTED]"
    );

    // Mask UPI IDs
    maskedText = maskedText.replace(
        /\b[A-Z0-9._-]{2,}@[A-Z][A-Z0-9.-]{1,}\b/gi,
        "[UPI REDACTED]"
    );

    return maskedText;
}


// ==========================================
// CHARACTER COUNTER
// ==========================================

requestInput.addEventListener("input", () => {
    characterCount.textContent =
        `${requestInput.value.length} / 3000 characters`;
});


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


// ==========================================
// ORIGINAL REQUEST WITH EVIDENCE
// ==========================================


    originalRequest.replaceChildren();

function displayOriginalRequest(request, analysis) {
    originalRequest.replaceChildren();

    const confirmedItems = analysis.confirmed || [];
    const unclearItems = analysis.unclear || [];

    const evidenceItems = [
        ...confirmedItems.map(item => ({
            ...item,
            evidenceType: "confirmed-evidence"
        })),
        ...unclearItems.map(item => ({
            ...item,
            evidenceType: "unclear-evidence"
        }))
    ]
    .filter(item =>
        Array.isArray(item.span) &&
        item.span.length === 2 &&
        Number.isInteger(item.span[0]) &&
        Number.isInteger(item.span[1]) &&
        item.span[0] >= 0 &&
        item.span[1] > item.span[0] &&
        item.span[1] <= request.length
    )
    .map(item => ({
        start: item.span[0],
        end: item.span[1],
        type: item.evidenceType
    }))
    .sort((a, b) => a.start - b.start);

    let position = 0;

    evidenceItems.forEach(evidence => {
        if (evidence.start < position) return;

        originalRequest.appendChild(
            document.createTextNode(
                request.slice(position, evidence.start)
            )
        );

        const mark = createElement(
            "mark",
            evidence.type,
            request.slice(evidence.start, evidence.end)
        );

        originalRequest.appendChild(mark);
        position = evidence.end;
    });

    originalRequest.appendChild(
        document.createTextNode(request.slice(position))
    );
}

// ==========================================
// CONFIRMED REQUIREMENTS
// ==========================================

function displayConfirmed(items) {
    confirmedResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            confirmedResults,
            "No confirmed requirements found."
        );
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(
            createElement("p", "", item.item)
        );

        card.appendChild(
            createElement(
                "small",
                "",
                `Evidence: "${item.source_quote}"`
            )
        );

        confirmedResults.appendChild(card);
    });
}


// ==========================================
// CONFLICT ALERT
// ==========================================

function displayConflictAlert(items) {
    const oldAlert = resultsSection.querySelector(".conflict-alert");

    if (oldAlert) {
        oldAlert.remove();
    }

    const conflicts = items.filter(
        item => item.status === "conflict"
    );

    if (conflicts.length < 2) {
        return;
    }

    const alert = createElement("div", "conflict-alert");

    alert.setAttribute("role", "alert");

    alert.appendChild(
        createElement("h3", "", "Conflict Detected")
    );

    alert.appendChild(
        createElement(
            "p",
            "",
            "Two or more conflicting requirements were found. Please clarify which option is correct."
        )
    );

    const list = createElement("ul");

    conflicts.forEach(item => {
        const statement = `${item.item}: "${item.source_quote}"`;

        list.appendChild(
            createElement("li", "", statement)
        );
    });

    alert.appendChild(list);

    resultsSection.insertBefore(
        alert,
        resultsSection.firstElementChild
    );
}


// ==========================================
// UNCLEAR REQUIREMENTS
// ==========================================

function displayUnclear(items) {
    unclearResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            unclearResults,
            "No unclear requirements found."
        );
        return;
    }

    // Show conflicting requirements first
    const sortedItems = [...items].sort((a, b) => {
        if (a.status === "conflict" && b.status !== "conflict") {
            return -1;
        }

        if (a.status !== "conflict" && b.status === "conflict") {
            return 1;
        }

        return 0;
    });

    sortedItems.forEach(item => {
        const card = createElement("div", "result-item");

        if (item.status === "conflict") {
            card.classList.add("conflict-result-item");
        }

        card.appendChild(
            createElement("p", "", item.item)
        );

        card.appendChild(
            createElement(
                "small",
                "",
                `Evidence: "${item.source_quote}"`
            )
        );

        card.appendChild(
            createElement(
                "small",
                "",
                `Risk: ${(item.risk || "med").toUpperCase()}`
            )
        );

        card.appendChild(
            createElement(
                "small",
                "",
                `Status: ${(item.status || "unclear").replaceAll("_", " ")}`
            )
        );

        unclearResults.appendChild(card);
    });
}


// ==========================================
// MISSING INFORMATION
// ==========================================

function displayMissing(items) {
    missingResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            missingResults,
            "No missing information found."
        );
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(
            createElement("p", "", item.field)
        );

        card.appendChild(
            createElement("small", "", item.status)
        );

        card.appendChild(
            createElement(
                "small",
                "",
                `Risk: ${(item.risk || "med").toUpperCase()}`
            )
        );

        missingResults.appendChild(card);
    });
}


// ==========================================
// EXCLUDED REQUIREMENTS
// ==========================================

function displayExcluded(items) {
    excludedResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            excludedResults,
            "No excluded requirements found."
        );
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(
            createElement("p", "", item.item)
        );

        card.appendChild(
            createElement(
                "small",
                "",
                `Source: "${item.source_quote}"`
            )
        );

        excludedResults.appendChild(card);
    });
}


// ==========================================
// DEFINITION OF DONE
// ==========================================

function displayDefinitionOfDone(items) {
    definitionResults.replaceChildren();

    if (!items.length) {
        showEmptyMessage(
            definitionResults,
            "No completion criteria provided."
        );
        return;
    }

    items.forEach(item => {
        const card = createElement("div", "result-item");

        card.appendChild(
            createElement("p", "", item.criterion)
        );

        card.appendChild(
            createElement("small", "", item.status)
        );

        definitionResults.appendChild(card);
    });
}


// ==========================================
// CLIENT QUESTIONS
// ==========================================

function displayQuestions(items) {
    questionResults.replaceChildren();

    const tierNames = {
        1: "Scope & Deliverables",
        2: "Timeline & Budget",
        3: "Content Ownership",
        4: "Visual Preferences"
    };

    if (!items.length) {
        showEmptyMessage(
            questionResults,
            "No client questions generated."
        );
        return;
    }

    for (let tier = 1; tier <= 4; tier++) {
        const tierItems = items.filter(
            item => item.tier === tier
        );

        if (!tierItems.length) continue;

        const group = createElement("div", "question-tier");

        group.appendChild(
            createElement(
                "h4",
                "question-tier-title",
                `Tier ${tier}: ${tierNames[tier]}`
            )
        );

        tierItems.forEach(item => {
            const card = createElement("div", "result-item");

            card.appendChild(
                createElement("p", "", item.question)
            );

            card.appendChild(
                createElement(
                    "small",
                    "",
                    `Category: ${item.category}`
                )
            );

            group.appendChild(card);
        });

        questionResults.appendChild(group);
    }
}


// ==========================================
// DISPLAY ALL ANALYSIS RESULTS
// ==========================================

function displayAnalysis(data) {
    const analysis = data.analysis;

    const confirmed = Array.isArray(analysis.confirmed)
        ? analysis.confirmed : [];

    const unclear = Array.isArray(analysis.unclear)
        ? analysis.unclear : [];

    const missing = Array.isArray(analysis.missing)
        ? analysis.missing : [];

    const excluded = Array.isArray(analysis.excluded)
        ? analysis.excluded : [];

    const definition = Array.isArray(analysis.definition_of_done)
        ? analysis.definition_of_done : [];

    const questions = Array.isArray(analysis.questions)
        ? analysis.questions : [];

    const request = typeof data.original_request === "string"
        ? data.original_request : requestInput.value;

    displayConflictAlert(unclear);

    displayOriginalRequest(request, {
        confirmed,
        unclear
    });

    displayConfirmed(confirmed);
    displayUnclear(unclear);
    displayMissing(missing);
    displayExcluded(excluded);
    displayDefinitionOfDone(definition);
    displayQuestions(questions);

    resultsSection.hidden = false;

    resultsSection.scrollIntoView({
        behavior: "smooth",
        block: "start"
    });
}


// ==========================================
// ANALYZE BUTTON
// ==========================================

async function handleAnalysis() {
    const projectRequest = requestInput.value.trim();

    if (!projectRequest) {
        statusMessage.textContent =
            "Please enter your project description first.";

        requestInput.focus();
        return;
    }

    analyzeButton.disabled = true;

    analyzeButton.querySelector("span").textContent =
        "Analyzing...";

    statusMessage.textContent =
        "Connecting to BriefReady AI. Please wait...";

    resultsSection.hidden = true;

    try {
        await checkBackendHealth();

        const maskedRequest = maskSensitiveInfo(projectRequest);

        const response = await analyzeProjectRequest(maskedRequest);

        if (!response.analysis) {
            throw new Error(
                "The backend returned an invalid analysis."
            );
        }

        displayAnalysis(response);

        statusMessage.textContent =
            "Analysis completed successfully!";

    } catch (error) {
        statusMessage.textContent = error.message;

        console.error("BriefReady error:", error);

    } finally {
        analyzeButton.disabled = false;

        analyzeButton.querySelector("span").textContent =
            "Analyze Request";
    }
}


// ==========================================
// EVENT LISTENER
// ==========================================

analyzeButton.addEventListener("click", handleAnalysis);
