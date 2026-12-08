
from app import app

client = app.test_client()

# Test 1: Invalid JSON
response1 = client.post(
    "/api/analyze",
    data="not valid json",
    content_type="application/json"
)

print("\nTEST 1 — INVALID JSON")
print("Status:", response1.status_code)
print("Response:", response1.get_json())

# Test 2: Empty request
response2 = client.post(
    "/api/analyze",
    json={"request": ""}
)

print("\nTEST 2 — EMPTY REQUEST")
print("Status:", response2.status_code)
print("Response:", response2.get_json())

# Test 3: Request exceeding 3000 characters
response3 = client.post(
    "/api/analyze",
    json={"request": "A" * 3001}
)

print("\nTEST 3 — LONG REQUEST")
print("Status:", response3.status_code)
print("Response:", response3.get_json())
