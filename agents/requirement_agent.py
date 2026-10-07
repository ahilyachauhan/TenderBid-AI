import json
import re
from typing import List

from pydantic import BaseModel, field_validator

from backend.llm_service import generate_response


# =========================================================
# Data Model
# =========================================================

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
        value = value.lower().strip()

        allowed = {
            "eligibility",
            "technical",
            "commercial",
            "schedule",
            "legal",
            "other",
        }

        if value not in allowed:
            raise ValueError(
                f"Invalid category: {value}"
            )

        return value

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value):
        return max(
            0.0,
            min(1.0, value)
        )


# =========================================================
# Requirement Keywords
# =========================================================

REQUIREMENT_KEYWORDS = [
    "minimum",
    "required",
    "must",
    "shall",
    "eligibility",
    "qualification",
    "experience",
    "turnover",
    "insurance",
    "reference",
    "references",
    "deadline",
    "contract",
    "technical",
    "certificate",
    "certification",
    "bim",
    "employees",
    "employee",
    "financial",
    "security",
    "guarantee",
    "penalty",
    "payment",
    "criteria",
    "umsatz",
    "mindestanforderung",
    "nachweis",
    "referenzen",
    "versicherung",
    "mitarbeiter",
    "frist",
    "eignung",
    "ausschlussgründen",
    "berufsregister",
]


ALLOWED_CATEGORIES = {
    "eligibility",
    "technical",
    "commercial",
    "schedule",
    "legal",
    "other",
}


# =========================================================
# Page Relevance
# =========================================================

def is_relevant_page(text: str) -> bool:

    text_lower = text.lower()

    matches = sum(
        1
        for keyword in REQUIREMENT_KEYWORDS
        if keyword in text_lower
    )

    return matches >= 2


# =========================================================
# Extract Relevant Sentences
# =========================================================

def extract_relevant_text(
    text: str,
    max_chars: int = 2200
) -> str:
    """
    Extract only sentences/lines likely to contain
    requirements.

    This keeps the local Llama prompt small.
    """

    lines = re.split(
        r"[\n\r]+",
        text
    )

    relevant = []

    for line in lines:

        line = line.strip()

        if not line:
            continue

        lower = line.lower()

        if any(
            keyword in lower
            for keyword in REQUIREMENT_KEYWORDS
        ):
            relevant.append(line)

    result = "\n".join(
        relevant
    )

    return result[:max_chars]


# =========================================================
# Clean LLM JSON
# =========================================================

def clean_json_response(
    response: str
) -> str:

    if not response:
        return "[]"

    response = response.strip()

    response = response.replace(
        "```json",
        ""
    )

    response = response.replace(
        "```JSON",
        ""
    )

    response = response.replace(
        "```",
        ""
    )

    response = response.strip()

    start = response.find("[")

    end = response.rfind("]")

    if (
        start != -1
        and end != -1
        and end > start
    ):
        return response[
            start:end + 1
        ]

    return response


# =========================================================
# Validate Requirements
# =========================================================

def validate_requirements(
    parsed,
    page_number: int
) -> List[TenderRequirement]:

    if not isinstance(
        parsed,
        list
    ):
        return []

    requirements = []

    for item in parsed:

        if not isinstance(
            item,
            dict
        ):
            continue

        if not {
            "category",
            "requirement_text",
            "mandatory",
        }.issubset(
            item.keys()
        ):
            continue

        try:

            category = str(
                item["category"]
            ).lower().strip()

            if category not in ALLOWED_CATEGORIES:
                continue

            requirement_text = str(
                item["requirement_text"]
            ).strip()

            if not requirement_text:
                continue

            mandatory_value = item.get(
                "mandatory",
                False
            )

            if isinstance(
                mandatory_value,
                bool
            ):
                mandatory = mandatory_value

            else:
                mandatory = str(
                    mandatory_value
                ).lower().strip() in {
                    "true",
                    "yes",
                    "required",
                    "mandatory",
                }

            value = item.get(
                "value"
            )

            if value is not None:
                value = str(
                    value
                ).strip()

            confidence = float(
                item.get(
                    "confidence",
                    0.8
                )
            )

            confidence = max(
                0.0,
                min(
                    1.0,
                    confidence
                )
            )

            requirement = TenderRequirement(
                category=category,
                requirement_text=requirement_text,
                mandatory=mandatory,
                value=value,
                source_page=page_number,
                confidence=confidence,
            )

            requirements.append(
                requirement
            )

        except (
            TypeError,
            ValueError,
            KeyError,
        ):
            continue

    return requirements


# =========================================================
# Main Extraction Function
# =========================================================

def extract_requirements(
    pages: List[dict]
) -> List[TenderRequirement]:

    all_requirements = []

    # =====================================================
    # Find Relevant Pages
    # =====================================================

    relevant_pages = []

    for page in pages:

        text = page.get(
            "text",
            ""
        ).strip()

        if not text:
            continue

        if is_relevant_page(
            text
        ):
            relevant_pages.append(
                page
            )

    print(
        f"Found {len(relevant_pages)} potentially relevant pages "
        f"out of {len(pages)} total pages."
    )

    # =====================================================
    # Process Pages
    # =====================================================

    for page in relevant_pages:

        page_number = page[
            "page_number"
        ]

        # -------------------------------------------------
        # Extract only relevant lines.
        # This is much smaller than sending the whole page.
        # -------------------------------------------------

        text = extract_relevant_text(
            page["text"],
            max_chars=2200
        )

        if not text:
            print(
                f"No relevant text found on page "
                f"{page_number}."
            )
            continue

        print(
            f"Extracting requirements from page "
            f"{page_number}..."
        )

        # =================================================
        # Short Prompt
        # =================================================

        prompt = f"""
Extract explicit tender requirements from the text below.

ONLY use the supplied text.
DO NOT invent information.

Return ONLY a JSON ARRAY.

Each item must contain:

category
requirement_text
mandatory
value
source_page
confidence

Allowed categories:

eligibility
technical
commercial
schedule
legal
other

Rules:

- Extract only explicit requirements.
- Preserve numbers and EUR amounts.
- Preserve dates and deadlines.
- Preserve employee counts.
- Preserve reference requirements.
- Preserve insurance requirements.
- Preserve BIM requirements.
- Do not invent experience years.
- Do not infer missing values.
- Do not use outside knowledge.
- source_page must be {page_number}.
- If there are no requirements, return [].
- Maximum 8 requirements.

PAGE {page_number}:

{text}

Return ONLY JSON.
"""

        try:

            response = generate_response(
                prompt
            )

            cleaned = clean_json_response(
                response
            )

            try:

                parsed = json.loads(
                    cleaned
                )

            except json.JSONDecodeError:

                print(
                    f"Invalid JSON returned on "
                    f"page {page_number}. Skipping page."
                )

                continue

            requirements = validate_requirements(
                parsed,
                page_number
            )

            for requirement in requirements:

                all_requirements.append(
                    requirement
                )

        except Exception as error:

            print(
                f"Requirement extraction failed "
                f"on page {page_number}: {error}"
            )

    # =====================================================
    # Remove Duplicates
    # =====================================================

    unique_requirements = []

    seen = set()

    for requirement in all_requirements:

        normalized_text = " ".join(
            requirement.requirement_text
            .lower()
            .split()
        )

        key = (
            requirement.category.lower(),
            normalized_text,
            requirement.value,
        )

        if key in seen:
            continue

        seen.add(key)

        unique_requirements.append(
            requirement
        )

    print(
        f"Extracted "
        f"{len(unique_requirements)} unique requirements."
    )

    return unique_requirements