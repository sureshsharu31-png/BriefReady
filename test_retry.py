
from unittest.mock import patch, Mock
from gemini_service import extract_requirements, client

fake_response = Mock()
fake_response.text = """
{
    "requirements": [],
    "missing": [],
    "proposed_dod": []
}
"""

with patch.object(
    client.models,
    "generate_content",
    side_effect=[
        RuntimeError("Simulated temporary failure"),
        fake_response
    ]
) as mocked_call:

    result = extract_requirements(
        "Build a student attendance website."
    )

    print("Gemini call attempts:", mocked_call.call_count)
    print("Extraction successful:", result is not None)

    if mocked_call.call_count == 2 and result is not None:
        print("RETRY TEST PASSED")
    else:
        print("RETRY TEST FAILED")
