
import json
import re
from typing import List

from pydantic import BaseModel, field_validator

from backend.llm_service import generate_response


# ============================================================
# Data Model
# ============================================================

class TenderRequirement(BaseModel):
    category: str
    requirement_text: str
    mandatory: bool
    value: str | None = None
    source_page: int | None = None
    confidence: float = 0.0

    @field_validator("category")
    @classmethod
    def validate_category(cls, value):
        value = str(value).lower().strip()

        allowed = {
            "eligibility",
            "technical",
            "commercial",
            "schedule",
            "legal",
            "other",
        }

        if value not in allowed:
            return "other"

        return value

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value):
        return max(0.0, min(1.0, float(value)))


# ============================================================
# Requirement Keywords
# ============================================================

REQUIREMENT_KEYWORDS = [
    "minimum", "required", "must", "shall",
    "eligibility", "qualification", "experience",
    "turnover", "insurance", "reference", "references",
    "deadline", "contract", "technical", "certificate",
    "certification", "bim", "employees", "employee",
    "financial", "security", "guarantee", "penalty",
    "payment", "criteria", "umsatz", "mindestanforderung",
    "nachweis", "referenzen", "versicherung", "mitarbeiter",
    "frist", "eignung", "ausschlussgründen",
    "berufsregister", "submission", "electronic", "offer",
    "bid", "capacity", "professional", "economic",
]


ALLOWED_CATEGORIES = {
    "eligibility",
    "technical",
    "commercial",
    "schedule",
    "legal",
    "other",
}


# ============================================================
# Text Preparation
# ============================================================


def prepare_page_text(text: str, max_chars: int = 12000) -> str:
    """Preserve the original order of tender text."""
    if not text:
        return ""

    cleaned_lines = []

    for line in re.split(r"[\r\n]+", text):
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            cleaned_lines.append(line)

    # Do not reorder requirements and their surrounding context.
    cleaned_text = "\n".join(cleaned_lines)

    if len(cleaned_text) > max_chars:
        print(
            f"Warning: page text truncated from "
            f"{len(cleaned_text)} to {max_chars} characters."
        )

    return cleaned_text[:max_chars]


# ============================================================
# Clean JSON
# ============================================================

def clean_json_response(response: str) -> str:
    """Extract the requirements array from the model's JSON response."""

    if not response:
        return "[]"

    response = response.strip()

    response = re.sub(
        r"```(?:json)?\s*",
        "",
        response,
        flags=re.IGNORECASE,
    )
    response = response.replace("```", "").strip()

    # First handle the expected JSON object:
    # {"requirements": [...]}
    try:
        parsed = json.loads(response)

        if isinstance(parsed, list):
            return json.dumps(parsed)

        if isinstance(parsed, dict):
            requirements = parsed.get("requirements", [])

            if isinstance(requirements, list):
                return json.dumps(requirements)

            raise ValueError(
                "JSON field 'requirements' must be an array."
            )

    except json.JSONDecodeError:
        pass

    # Fallback for a response containing a bare JSON array.
    start = response.find("[")
    end = response.rfind("]")

    if start != -1 and end > start:
        return response[start:end + 1]

    raise ValueError("No valid requirements JSON array was found.")


# ============================================================
# Validate Requirements
# ============================================================

def validate_requirements(
    parsed,
    page_number: int,
) -> List[TenderRequirement]:

    if not isinstance(parsed, list):
        return []

    requirements = []

    for item in parsed:
        if not isinstance(item, dict):
            continue

        requirement_text = str(
            item.get("requirement_text", "")
        ).strip()

        if not requirement_text:
            continue

        category = str(
            item.get("category", "other")
        ).lower().strip()

        if category not in ALLOWED_CATEGORIES:
            category = "other"

        mandatory_value = item.get("mandatory", False)

        if isinstance(mandatory_value, bool):
            mandatory = mandatory_value
        else:
            mandatory = str(mandatory_value).lower().strip() in {
                "true",
                "yes",
                "required",
                "mandatory",
                "must",
                "shall",
            }

        value = item.get("value")

        if value is not None:
            value = str(value).strip()

        try:
            confidence = float(item.get("confidence", 0.8))
        except (TypeError, ValueError):
            confidence = 0.8

        confidence = max(0.0, min(1.0, confidence))

        requirements.append(
            TenderRequirement(
                category=category,
                requirement_text=requirement_text,
                mandatory=mandatory,
                value=value,
                # Use the actual page being processed.
                source_page=page_number,
                confidence=confidence,
            )
        )

    return requirements


# ============================================================
# Extract Requirements
# ============================================================

def extract_requirements(
    pages: List[dict],
) -> List[TenderRequirement]:

    all_requirements = []

    print(
        f"Starting requirement extraction from {len(pages)} pages."
    )

    for page in pages:
        page_number = page.get("page_number")

        page_text = str(page.get("text", "")).strip()

        if not page_text:
            print(f"Skipping empty page {page_number}.")
            continue

        text = prepare_page_text(page_text, max_chars=12000)

        if not text:
            print(f"No usable text on page {page_number}.")
            continue

        print(f"Extracting requirements from page {page_number}...")

        prompt = f"""
You are an expert tender and procurement analyst.

Analyze ONLY the supplied tender page.

Extract explicit requirements, eligibility criteria, technical
criteria, commercial conditions, legal conditions, and schedule
requirements relevant to deciding whether a company should BID
or NO-BID.

RULES:
1. Use only the supplied page text. Never invent information.
2. Preserve exact numbers, currencies, dates, deadlines, and units.
3. Extract individual requirements separately.
4. Include mandatory and important non-mandatory requirements.
5. Set source_page to {page_number} for every requirement.
6. Return an empty requirements array only if this page genuinely
   contains no explicit tender requirements.
7. Do not summarize the entire tender.
8. Extract up to 20 individual requirements from this page.
9. Return valid JSON only, with no Markdown or explanation.
10. The top-level response MUST be a JSON object with a
    "requirements" array.

A requirement may concern:
- Minimum experience or turnover
- Employee counts or professional registration
- Certifications, insurance, or project references
- Technical capability or BIM
- Financial capacity, security, or guarantees
- Submission or delivery deadlines
- Contract, payment, or penalty conditions
- Electronic submission, language, or joint bidding
- Legal conditions or exclusion criteria

Required JSON structure:
{{
  "requirements": [
    {{
      "category": "eligibility",
      "requirement_text": "Minimum annual turnover of EUR 10 million",
      "mandatory": true,
      "value": "EUR 10 million",
      "source_page": {page_number},
      "confidence": 0.95
    }}
  ]
}}

Allowed categories:
eligibility, technical, commercial, schedule, legal, other

If there are no requirements, return:
{{"requirements": []}}

PAGE NUMBER:
{page_number}

TENDER PAGE TEXT:
{text}

Return ONLY the JSON object.
"""

        try:
            response = generate_response(prompt)

            if not response:
                print(f"No LLM response for page {page_number}.")
                continue

            cleaned = clean_json_response(response)
            parsed = json.loads(cleaned)

            requirements = validate_requirements(
                parsed,
                page_number,
            )

            print(
                f"Page {page_number}: "
                f"{len(requirements)} requirements extracted."
            )

            all_requirements.extend(requirements)

        
        except Exception as error:
            print(
                f"Requirement extraction failed on page "
                f"{page_number}: "
                f"{type(error).__name__}: {error}"
            )


    # ========================================================
    # Remove duplicates
    # ========================================================

    unique_requirements = []
    seen = set()

    for requirement in all_requirements:
        normalized_text = " ".join(
            requirement.requirement_text.lower().split()
        )

        key = (
            requirement.category,
            normalized_text,
            requirement.value,
        )

        if key in seen:
            continue

        seen.add(key)
        unique_requirements.append(requirement)

    print(
        f"Extracted {len(unique_requirements)} "
        f"unique requirements."
    )

    return unique_requirements
