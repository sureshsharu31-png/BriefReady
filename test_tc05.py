
from verifier import find_quote_span

original_text = "Build a student app — with “smart quotes” and emojis 🚀."

quote = "“smart quotes”"

span = find_quote_span(original_text, quote)

print("\nTC-05 TEST RESULT:")
print("Original text:", original_text)
print("Quote:", quote)
print("Span:", span)

if span is not None:
    print("Matched text:", original_text[span[0]:span[1]])
