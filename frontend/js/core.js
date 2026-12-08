// ==========================================
// BRIEFREADY - PURE BROWSER LOGIC
//
// These functions do not touch the DOM, so the same file runs in the page and
// in a Node test. App.js owns rendering; this file owns the rules.
// ==========================================

(function (root, factory) {
    const api = factory();

    if (typeof module === "object" && module.exports) {
        module.exports = api;
    } else {
        root.BriefReadyCore = api;
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {

    // ==========================================
    // PII MASKING
    // ==========================================

    const EMAIL_PATTERN =
        /\b[A-Z0-9._%+-]+@[A-Z0-9-]+(?:\.[A-Z0-9-]+)*\.[A-Z]{2,}\b/gi;

    const UPI_PATTERN = /\b[A-Z0-9._-]{2,}@[A-Z][A-Z0-9]{1,}\b/gi;

    const PHONE_PREFIXED_PATTERN = /(?<!\d)(?:\+|00)?91[\s-]?\d{10}(?!\d)/g;

    const PHONE_GROUPED_PATTERN = /(?<!\d)[6-9]\d{4}[\s-]\d{5}(?!\d)/g;

    const BARE_MOBILE_PATTERN = /(?<!\d)[6-9]\d{9}(?!\d)/g;

    const CURRENCY_CONTEXT =
        /(?:₹|\brs\.?|\binr\b|\$|\busd\b|\beur\b|\b(?:amount|budget|cost|price|total|salary|worth|fee|quote)\b[^\d]{0,20})$/i;

    function replaceNumbered(text, pattern, template) {
        let count = 0;

        const replaced = text.replace(pattern, () => {
            count += 1;
            return template.replace("{n}", String(count));
        });

        return { text: replaced, count };
    }

    function maskPhoneNumbers(text) {
        // One counter for every phone shape, so placeholders never repeat.
        let count = 0;

        const nextPlaceholder = () => {
            count += 1;
            return `[PHONE_${count}]`;
        };

        let masked = text.replace(PHONE_PREFIXED_PATTERN, nextPlaceholder);
        masked = masked.replace(PHONE_GROUPED_PATTERN, nextPlaceholder);

        const whole = masked;

        masked = whole.replace(BARE_MOBILE_PATTERN, (match, offset) => {
            const before = whole.slice(Math.max(0, offset - 24), offset);

            // A ten-digit amount is money, not a phone number.
            if (CURRENCY_CONTEXT.test(before)) {
                return match;
            }

            return nextPlaceholder();
        });

        return { text: masked, count };
    }

    function maskSensitiveInfo(text) {
        let masked = String(text);
        const counts = { email: 0, phone: 0, upi: 0, total: 0 };

        const email = replaceNumbered(masked, EMAIL_PATTERN, "[EMAIL_{n}]");
        masked = email.text;
        counts.email = email.count;

        const upi = replaceNumbered(masked, UPI_PATTERN, "[UPI_{n}]");
        masked = upi.text;
        counts.upi = upi.count;

        const phone = maskPhoneNumbers(masked);
        masked = phone.text;
        counts.phone = phone.count;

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
    // QUSTIONS
    // ==========================================

    const PRIORITY_GROUPS = [
        { priority: 1, title: "Conflicts to settle first" },
        { priority: 2, title: "Needs clarification" },
        { priority: 3, title: "Still missing" }
    ];

    // The current API sends `priority`; older deployments sent `tier`.
    function questionPriority(item) {
        if (Number.isInteger(item.priority)) {
            return item.priority;
        }

        if (Number.isInteger(item.tier)) {
            return Math.min(item.tier, 3);
        }

        return 3;
    }

    function buildQuestionsText(questions, format) {
        const groups = PRIORITY_GROUPS
            .map(group => ({
                ...group,
                items: (questions || []).filter(
                    item => questionPriority(item) === group.priority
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

    function buildDraftBrief(data, preparedOn) {
        const analysis = (data && data.analysis) || {};

        const confirmed = analysis.confirmed || [];
        const unclear = analysis.unclear || [];
        const missing = analysis.missing || [];
        const proposed = analysis.proposed_blockers || [];
        const excluded = analysis.excluded || [];
        const questions = analysis.questions || [];

        const done = analysis.definition_of_done || [];

        const confirmedDone = done
            .filter(item => item.status === "Confirmed")
            .map(item => item.criterion);

        const proposedDone = done
            .filter(item => item.status !== "Confirmed")
            .map(item => item.criterion);

        const date = preparedOn || new Date().toLocaleDateString();

        const lines = [];

        lines.push("DRAFT BRIEF (human review required)");
        lines.push(`Prepared: ${date}`);
        lines.push("");

        section(
            lines,
            "CONFIRMED REQUIREMENTS",
            confirmed.map(
                item => `${item.item}  [evidence: "${item.source_quote}"]`
            ),
            "None yet. Nothing in the request could be confirmed."
        );

        section(
            lines,
            "PROPOSED BLOCKERS (NEEDS APPROVAL)",
            proposed.map(item => `${item.item} - proposed, not confirmed`),
            "None proposed."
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

        lines.push(
            "This draft was generated from the client request and must be "
            + "reviewed by a person."
        );

        return lines.join("\n");
    }

    return {
        maskSensitiveInfo,
        describeMasking,
        PRIORITY_GROUPS,
        questionPriority,
        buildQuestionsText,
        buildDraftBrief
    };
});
