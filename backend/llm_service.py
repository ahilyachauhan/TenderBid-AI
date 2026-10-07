import os
from dotenv import load_dotenv
from google import genai
import ollama

load_dotenv()

# ============================================================
# Configuration
# ============================================================

gemini_api_key = os.getenv("GEMINI_API_KEY")

if not gemini_api_key:
    raise ValueError("GEMINI_API_KEY is not set in .env")

gemini_client = genai.Client(api_key=gemini_api_key)

GEMINI_MODEL = "gemini-2.5-flash"
OLLAMA_MODEL = "llama3.2:1b"

# Gemini starts as available.
# Once quota/rate-limit is detected, we switch to Llama
# for the remaining requests.
gemini_available = True


# ============================================================
# Gemini
# ============================================================

def generate_with_gemini(prompt: str) -> str:

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt
    )

    return response.text


# ============================================================
# Local Llama
# ============================================================

def generate_with_llama(prompt: str) -> str:

    print("LLM Provider: Local Llama")

    response = ollama.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
       options={
    "temperature": 0,
    "num_predict": 512
}
    )

    return response["message"]["content"]


# ============================================================
# LLM Router
# ============================================================

def generate_response(prompt: str) -> str:

    global gemini_available

    # --------------------------------------------------------
    # If Gemini has already hit quota, don't try it again.
    # --------------------------------------------------------

    if not gemini_available:

        return generate_with_llama(prompt)

    # --------------------------------------------------------
    # Try Gemini
    # --------------------------------------------------------

    try:

        print("LLM Provider: Gemini")

        response = generate_with_gemini(prompt)

        print("Gemini response received.")

        return response

    except Exception as error:

        error_message = str(error).lower()

        # ----------------------------------------------------
        # Gemini quota/rate limit
        # ----------------------------------------------------

        if (
            "429" in error_message
            or "resource_exhausted" in error_message
            or "quota" in error_message
            or "rate limit" in error_message
        ):

            print("Gemini quota/rate limit reached.")
            print("Switching to local Llama for remaining requests.")

            gemini_available = False

            return generate_with_llama(prompt)

        # ----------------------------------------------------
        # Other Gemini errors
        # ----------------------------------------------------

        print(f"Gemini failed: {error}")
        print("Switching to local Llama.")

        gemini_available = False

        return generate_with_llama(prompt)
