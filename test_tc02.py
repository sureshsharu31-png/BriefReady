
from schemas import GeminiExtraction, ExtractedRequirement
from verifier import verify_extraction

# The actual user request
original_text = "Build a student attendance website using Python."

# Simulate an AI response containing a fabricated quote
fake_extraction = GeminiExtraction(
    requirements=[
        ExtractedRequirement(
            item="Include blockchain payments",
            source_quote="The website must support blockchain payments",
            kind="requirement"
        )
    ],
    missing=[],
    proposed_dod=[]
)

# Verify the AI response
result = verify_extraction(original_text, fake_extraction)

print("\nTC-02 TEST RESULT:")
print(result.model_dump_json(indent=2))
