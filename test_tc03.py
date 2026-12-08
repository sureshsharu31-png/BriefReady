
from schemas import GeminiExtraction, ExtractedRequirement
from verifier import verify_extraction

original_text = (
    "I might want a payment gateway. "
    "Do not include social login."
)

test_extraction = GeminiExtraction(
    requirements=[
        ExtractedRequirement(
            item="Payment gateway",
            source_quote="I might want a payment gateway",
            kind="requirement"
        ),
        ExtractedRequirement(
            item="Social login",
            source_quote="Do not include social login",
            kind="requirement"
        )
    ],
    missing=[],
    proposed_dod=[]
)

result = verify_extraction(original_text, test_extraction)

print("\nTC-03 TEST RESULT:")
print(result.model_dump_json(indent=2))
