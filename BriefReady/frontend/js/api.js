// ==========================================
// BRIEFREADY - API CLIENT
// ==========================================

const API_BASE_URL = (
    window.BRIEFREADY_API_BASE ||
    "https://briefready-1-1xpt.onrender.com"
).replace(/\/+$/, "");

// Long enough for a Render cold start plus a slow analysis.
const REQUEST_TIMEOUT_MS = 90000;

const STATUS_MESSAGES = {
    400: "That request could not be analysed. Please check the text and try again.",
    413: "That request is too long for the analyser.",
    429: "You have sent several requests in a short time. Please wait a few minutes and try again.",
    502: "The analysis service returned an unexpected response. Please try again.",
    503: "The analysis service is unavailable right now. Please try again in a minute.",
    504: "The analysis service took too long to respond. Please try again."
};

function describeFailure(status, payload) {
    if (payload && typeof payload.error === "string" && payload.error) {
        return payload.error;
    }

    return STATUS_MESSAGES[status] || "Project analysis failed.";
}


// ==========================================
// SEND A PROJECT REQUEST FOR ANALYSIS
// ==========================================

async function analyzeProjectRequest(projectRequest) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

    let response;

    try {
        response = await fetch(`${API_BASE_URL}/api/analyze`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ request: projectRequest }),
            signal: controller.signal
        });
    } catch (error) {
        if (error.name === "AbortError") {
            throw new Error(
                "The analysis is taking too long. The server may be waking up, "
                + "which can take up to a minute on a cold start. Please try again."
            );
        }

        throw new Error(
            "Could not reach the analysis service. Please check your connection "
            + "and try again."
        );
    } finally {
        clearTimeout(timeout);
    }

    let data = null;

    try {
        data = await response.json();
    } catch (error) {
        data = null;
    }

    if (!response.ok || !data || data.success !== true) {
        throw new Error(describeFailure(response.status, data));
    }

    if (!data.analysis) {
        throw new Error("The analysis service returned an incomplete result.");
    }

    return data;
}
