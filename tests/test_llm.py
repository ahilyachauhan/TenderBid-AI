from backend.llm_service import generate_response

response = generate_response(
    "Explain what a tender document is in one sentence."
)

print(response)