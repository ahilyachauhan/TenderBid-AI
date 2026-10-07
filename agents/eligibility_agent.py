import json
from typing import List
from pydantic import BaseModel, field_validator

from backend.llm_service import generate_response


class EligibilityAnalysis(BaseModel):
    requirement: str
    satisfied: bool | None
    reason: str
    evidence: str
    confidence: float

    @field_validator("confidence")
    @classmethod
    def validate_confidence(cls, value):
        if not 0 <= value <= 1:
            raise ValueError(
                "confidence must be between 0 and 1"
            )

        return value


def clean_json_response(response: str) -> str:
    """
    Remove Markdown code fences if the LLM returns them.
    """

    response = response.strip()

    if response.startswith("```json"):
        response = response[7:]

    elif response.startswith("```"):
        response = response[3:]

    if response.endswith("```"):
        response = response[:-3]

    return response.strip()


def analyze_eligibility(
    requirements: List[dict],
    company_profile: dict
):

    prompt = f"""
You are an enterprise tender eligibility analysis agent.

Your task is to compare tender eligibility requirements
against the company's actual profile.

TENDER REQUIREMENTS:
{json.dumps(requirements, indent=2)}

COMPANY PROFILE:
{json.dumps(company_profile, indent=2)}

For every eligibility requirement:

1. Determine whether the company satisfies it.
2. Use ONLY the information provided.
3. Do not invent missing information.
4. If there is insufficient information, use null for satisfied.
5. Give a short reason.
6. Provide the exact company information used as evidence.
7. Give confidence between 0 and 1.

IMPORTANT OUTPUT RULES:

Return ONLY a JSON ARRAY.

Each item MUST contain exactly:

requirement
satisfied
reason
evidence
confidence

"satisfied" must be:
true
false
or null.

"confidence" must be between 0 and 1.

Do not return an object containing a "results" field.
Do not use Markdown.
Do not add explanations outside the JSON array.

Required format:

[
    {{
        "requirement": "exact requirement",
        "satisfied": true,
        "reason": "Why the requirement is satisfied.",
        "evidence": "Company evidence supporting the decision.",
        "confidence": 0.95
    }}
]
"""

    try:

        response = generate_response(prompt)

        cleaned = clean_json_response(response)

        data = json.loads(cleaned)

        if not isinstance(data, list):
            raise ValueError(
                "Eligibility response must be a JSON array"
            )

        results = []

        for item in data:

            if not isinstance(item, dict):
                continue

            if "requirement" not in item:
                continue

            result = EligibilityAnalysis(
                requirement=str(
                    item["requirement"]
                ),
                satisfied=item.get(
                    "satisfied"
                ),
                reason=str(
                    item.get(
                        "reason",
                        "Insufficient information."
                    )
                ),
                evidence=str(
                    item.get(
                        "evidence",
                        ""
                    )
                ),
                confidence=float(
                    item.get(
                        "confidence",
                        0.0
                    )
                )
            )

            results.append(result)

        return results

    except (
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError
    ) as error:

        print(
            f"Could not parse eligibility analysis: {error}"
        )

        return []