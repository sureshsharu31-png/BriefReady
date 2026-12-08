
const API_BASE_URL = "https://briefready-1-1xpt.onrender.com";

// Check whether the backend is running
async function checkBackendHealth() {
    try {
        const response = await fetch(`${API_BASE_URL}/api/health`);

        if (!response.ok) {
            throw new Error("Backend health check failed.");
        }

        return await response.json();

    } catch (error) {
        console.error("Backend connection error:", error);
        throw new Error(
            "Cannot connect to the backend. Please make sure the Flask server is running."
        );
    }
}


// Send project request for AI analysis
async function analyzeProjectRequest(projectRequest) {
    try {
        const response = await fetch(`${API_BASE_URL}/api/analyze`, {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                request: projectRequest
            })
        });

        const data = await response.json();

        if (!response.ok || data.success !== true) {
            throw new Error(
                data.message || data.error || "Project analysis failed."
            );
        }

        if (!data.analysis) {
            throw new Error("Invalid response received from the backend.");
        }

        return data;

    } catch (error) {
        console.error("Analysis API error:", error);

        if (error instanceof TypeError) {
            throw new Error(
                "Unable to reach the backend. Check whether Flask is running."
            );
        }

        throw error;
    }
}
