from flask import Flask, request, jsonify
from flask_cors import CORS
from pii_masker import mask_pii

from gemini_service import extract_requirements
from verifier import verify_extraction

app = Flask(__name__)
CORS(app)

MAX_INPUT_LENGTH = 3000


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "BriefReady API"
    })


@app.post("/api/analyze")
def analyze():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Please send valid JSON."
        }), 400

    original_text = data.get("request", "")

    if not isinstance(original_text, str):
        return jsonify({
            "error": "Request must be text."
        }), 400

    original_text = original_text.strip()

    if not original_text:
        return jsonify({
            "error": "Please enter a project request."
        }), 400

    if len(original_text) > MAX_INPUT_LENGTH:
        return jsonify({
            "error": "Request must be 3000 characters or fewer."
        }), 400

    try:
        # Step 1: Mask personal information before sending to Gemini
        safe_text = mask_pii(original_text)

        # Step 2: Extract requirements using masked text
        extraction = extract_requirements(safe_text)

        # Step 3: Verify against the same masked text
        result = verify_extraction(
            safe_text,
            extraction
        )

        # Step 4: Return the verified brief
        return jsonify({
            "success": True,
            "original_request": safe_text,
            "analysis": result.model_dump(mode="json")
        }), 200

    except Exception:
        app.logger.exception("BriefReady analysis failed")

        return jsonify({
            "success": False,
            "error": "Analysis service is temporarily unavailable. Please try again."
        }), 503

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )