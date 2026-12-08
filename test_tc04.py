
from schemas import GeminiExtraction, ExtractedRequirement
from verifier import verify_extraction

original_text = (
    "The application must use MySQL. "
    "The application must use PostgreSQL."
)

test_extraction = GeminiExtraction(
    requirements=[
        ExtractedRequirement(
            item="Use MySQL",
            source_quote="The application must use MySQL",
            kind="requirement"
        ),
        ExtractedRequirement(
            item="Use PostgreSQL",
            source_quote="The application must use PostgreSQL",
            kind="requirement"
        )
    ],
    missing=[],
    proposed_dod=[]
)

result = verify_extraction(original_text, test_extraction)

print("\nTC-04 TEST RESULT:")
print(result.model_dump_json(indent=2))
