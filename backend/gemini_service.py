
import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

from schemas import GeminiExtraction

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your backend/.env file.")

client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=15000)
)

MODEL_NAME = "gemini-3.5-flash-lite"


def extract_requirements(project_text: str) -> GeminiExtraction:
    prompt = f"""
You are the requirement extraction engine for BriefReady.

Analyze the project request below.

Rules:
1. Extract only requirements explicitly stated by the user.
2. Never invent facts, deadlines, budgets, features, or decisions.
3. Use kind="requirement" for clearly stated requirements.
4. Use kind="unclear" for vague, uncertain, or conflicting statements.
5. Use kind="excluded" for explicitly rejected or excluded items.
6. Copy exact supporting text into source_quote.
7. List important details that are not specified under missing.
8. Suggested completion criteria must go under proposed_dod.
9. Do not decide that a requirement is confirmed. The backend verifier will check evidence separately.

Project request:
{project_text}
"""

    for attempt in range(2):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_json_schema=GeminiExtraction.model_json_schema()
                )
            )

            if not response.text:
                raise ValueError("Gemini returned an empty response.")

            return GeminiExtraction.model_validate_json(response.text)

        except Exception:
            if attempt == 1:
                raise

            time.sleep(1)

    raise RuntimeError("Gemini extraction failed after retry.")
