
# backend/llm_service.py

import os
import json
import time
import re
import threading

from dotenv import load_dotenv
from groq import Groq
from google import genai
from google.genai import types
import ollama

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GROQ_MODEL = "openai/gpt-oss-20b"
GEMINI_MODEL = "gemini-2.5-flash"
OLLAMA_MODEL = "llama3.2:1b"

GROQ_TIMEOUT = 15.0
GEMINI_TIMEOUT = 15000
OLLAMA_TIMEOUT = 15.0

GROQ_COOLDOWN_SECONDS = 90

groq_blocked_until = 0.0
groq_lock = threading.Lock()

groq_client = (
    Groq(
        api_key=GROQ_API_KEY,
        timeout=GROQ_TIMEOUT,
        max_retries=0,
    )
    if GROQ_API_KEY
    else None
)

gemini_client = (
    genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=GEMINI_TIMEOUT
        ),
    )
    if GEMINI_API_KEY
    else None
)

ollama_client = ollama.Client(
    host=os.getenv(
        "OLLAMA_HOST",
        "http://127.0.0.1:11434"
    ),
    timeout=OLLAMA_TIMEOUT,
)


# ============================================================
# JSON Detection and Parsing
# ============================================================

def requires_json(prompt: str) -> bool:
    text = prompt.lower()

    json_indicators = (
        "return only valid json",
        "return only one valid json",
        "return only json",
        "return a json object",
        "return only the json object",
        "return only a json object",
        "return only json array",
        "return only a json array",
        "valid json object",
        "json format:",
    )

    return any(
        indicator in text
        for indicator in json_indicators
    )


def extract_json(text: str) -> dict:
    if not text or not text.strip():
        raise ValueError("Empty LLM response.")

    cleaned = text.strip()

    cleaned = re.sub(
        r"^\s*```(?:json)?\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )

    cleaned = re.sub(
        r"\s*```\s*$",
        "",
        cleaned,
    )

    decoder = json.JSONDecoder()

    try:
        data = json.loads(cleaned)

    except json.JSONDecodeError:
        data = None

        for index, character in enumerate(cleaned):
            if character != "{":
                continue

            try:
                candidate, _ = decoder.raw_decode(
                    cleaned[index:]
                )

                if isinstance(candidate, dict):
                    data = candidate
                    break

            except json.JSONDecodeError:
                continue

    if not isinstance(data, dict):
        raise ValueError(
            "LLM response does not contain a valid JSON object."
        )

    return data


def validate_response(
    response: str,
    json_required: bool,
) -> str:
    if not response or not response.strip():
        raise ValueError("LLM returned an empty response.")

    if json_required:
        parsed = extract_json(response)

        return json.dumps(
            parsed,
            ensure_ascii=False,
        )

    return response.strip()


# ============================================================
# Groq Rate-Limit Handling
# ============================================================

def groq_available() -> bool:
    with groq_lock:
        return time.monotonic() >= groq_blocked_until


def block_groq_temporarily():
    global groq_blocked_until

    with groq_lock:
        groq_blocked_until = (
            time.monotonic()
            + GROQ_COOLDOWN_SECONDS
        )

    print(
        f"Groq rate limit reached. "
        f"Skipping Groq for {GROQ_COOLDOWN_SECONDS} seconds."
    )


# ============================================================
# Groq
# ============================================================

def generate_with_groq(
    prompt: str,
    json_required: bool = False,
) -> str:
    if groq_client is None:
        raise RuntimeError(
            "GROQ_API_KEY is not configured."
        )

    if not groq_available():
        raise RuntimeError(
            "Groq is temporarily unavailable due to rate limiting."
        )

    print(f"LLM Provider: Groq ({GROQ_MODEL})")

    kwargs = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an accurate enterprise document "
                    "analysis assistant. Never invent facts. "
                    "Follow the requested output format exactly. "
                    "When JSON is requested, return only one valid "
                    "JSON object without Markdown or commentary."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "temperature": 0,
        "max_tokens": 2048,
    }

    # Intentionally do not set response_format here.
    # This avoids the constrained JSON mode that produced
    # json_validate_failed in the observed Groq logs.
    # validate_response() still checks the returned JSON.

    try:
        response = groq_client.chat.completions.create(
            **kwargs
        )

    except Exception as error:
        if getattr(error, "status_code", None) == 429:
            block_groq_temporarily()
        raise

    if not response.choices:
        raise RuntimeError("Groq returned no choices.")

    choice = response.choices[0]
    content = choice.message.content

    if not content or not content.strip():
        raise RuntimeError(
            f"Groq returned empty content. "
            f"Finish reason: {choice.finish_reason}"
        )

    if choice.finish_reason == "length":
        raise RuntimeError("Groq response was truncated.")

    print(f"Groq returned {len(content)} characters.")

    return content.strip()


# ============================================================
# Gemini
# ============================================================

def generate_with_gemini(
    prompt: str,
    json_required: bool = False,
) -> str:
    if gemini_client is None:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured."
        )

    print(f"LLM Provider: Gemini ({GEMINI_MODEL})")

    config = types.GenerateContentConfig(
        temperature=0,
        max_output_tokens=2048,
        response_mime_type=(
            "application/json"
            if json_required
            else "text/plain"
        ),
    )

    response = gemini_client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=config,
    )

    content = getattr(response, "text", None)

    if not content or not content.strip():
        raise RuntimeError("Gemini returned empty content.")

    print(f"Gemini returned {len(content)} characters.")

    return content.strip()


# ============================================================
# Local Ollama
# ============================================================

def generate_with_llama(
    prompt: str,
    json_required: bool = False,
) -> str:
    print(f"LLM Provider: Local Llama ({OLLAMA_MODEL})")

    kwargs = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Analyze accurately. Never invent facts. "
                    "Follow the requested output format exactly."
                ),
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "options": {
            "temperature": 0,
            "num_predict": 2048,
        },
    }

    if json_required:
        kwargs["format"] = "json"

    response = ollama_client.chat(**kwargs)

    message = getattr(response, "message", None)
    content = getattr(message, "content", None)

    if not content and isinstance(response, dict):
        content = (
            response.get("message", {})
            .get("content", "")
        )

    if not content or not content.strip():
        raise RuntimeError(
            "Local Llama returned empty content."
        )

    print(f"Llama returned {len(content)} characters.")

    return content.strip()


# ============================================================
# Main Provider Fallback
# ============================================================

def generate_response(prompt: str) -> str:
    """
    Generate an LLM response with provider fallback.

    Order:
    1. Groq
    2. Gemini
    3. Local Ollama

    JSON responses are validated before being returned.
    """

    json_required = requires_json(prompt)

    print(f"JSON response required: {json_required}")

    providers = []

    if groq_client is not None and groq_available():
        providers.append(("Groq", generate_with_groq))

    if gemini_client is not None:
        providers.append(("Gemini", generate_with_gemini))

    providers.append(("Local Llama", generate_with_llama))

    errors = []

    for provider_name, generate in providers:
        try:
            result = generate(
                prompt,
                json_required=json_required,
            )

            validated = validate_response(
                result,
                json_required=json_required,
            )

            print(f"Using response from {provider_name}.")

            return validated

        except Exception as error:
            message = (
                f"{provider_name} failed: "
                f"{type(error).__name__}: {error}"
            )

            print(message)
            errors.append(message)

            print("Trying the next configured provider...")

    raise RuntimeError(
        "All LLM providers failed. " + " | ".join(errors)
    )

