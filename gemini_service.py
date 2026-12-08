
import os
from dotenv import load_dotenv
from google import genai
from google.genai import types

from schemas import GeminiExtraction

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. Check your backend/.env file."
    )

client = genai.Client(
    api_key=API_KEY,
    http_options=types.HttpOptions(timeout=15000)
)

MODEL_NAME = "gemini-3.5-flash-lite"


def extract_requirements(project_text: str) -> GeminiExtraction:

    prompt = f"""
You are the requirement extraction engine for BriefReady.

Analyze the project request carefully.

RULES:

1. Extract only requirements explicitly stated by the user.
2. Never invent facts, deadlines, budgets, features, or decisions.
3. Use kind="requirement" for clearly stated requirements.
4. Use kind="unclear" for vague, uncertain, or conflicting statements.
5. Use kind="excluded" for explicitly rejected or excluded items.
6. Copy exact supporting text into source_quote.
7. Never fabricate or paraphrase source_quote.
8. Suggested completion criteria must go under proposed_dod.
9. Do not decide that a requirement is confirmed. The backend verifier will check evidence separately.

MISSING INFORMATION CHECKLIST:

Check whether these details are explicitly provided:

- Project scope and required features
- User roles and permissions
- Technical stack and framework
- Database selection
- Authentication method
- Hosting and deployment
- Third-party integrations
- Project deadline and timeline
- Budget and cost constraints
- Content, images and document ownership
- UI/UX preferences and design references

10. Add genuinely unspecified details to the missing list.
11. Do not mark a detail missing if it is explicitly provided.
12. Do not assume irrelevant details are required.
13. Keep missing entries concise and specific.
14. Do not combine unrelated missing details.

OUTPUT REQUIREMENTS:

Return valid JSON matching the provided schema.
Do not include explanations outside the JSON.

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
            break

        except Exception:
            if attempt == 1:
                raise

    if not response.text:
        raise ValueError("Gemini returned an empty response.")

    return GeminiExtraction.model_validate_json(response.text)
