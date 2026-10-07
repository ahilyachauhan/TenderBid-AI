import json
from typing import List
from pydantic import BaseModel, field_validator

from backend.llm_service import generate_response


class CommercialRiskAnalysis(BaseModel):
    requirement: str
    risk_level: str
    reason: str
    evidence: str
    confidence: float

    @field_validator("risk_level")
    @classmethod
    def validate_risk_level(cls, value):
        value = value.upper().strip()

        if value not in {"LOW", "MEDIUM", "HIGH"}:
            raise ValueError(
                "risk_level must be LOW, MEDIUM, or HIGH"
            )

        return value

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
    Remove markdown code fences and surrounding text
    so that the remaining content can be parsed as JSON.
    """

    response = response.strip()

    if response.startswith("```json"):
        response = response[7:]

    elif response.startswith("```"):
        response = response[3:]

    if response.endswith("```"):
        response = response[:-3]

    return response.strip()


def analyze_commercial_risk(
    requirements: List[dict],
    company_profile: dict
):
    prompt = f"""
You are an enterprise tender commercial risk analysis agent.

Analyze ONLY the commercial and financial requirements
provided below.

TENDER REQUIREMENTS:
{json.dumps(requirements, indent=2)}

COMPANY PROFILE:
{json.dumps(company_profile, indent=2)}

For every commercial requirement:

1. Identify the commercial or financial risk.
2. Classify risk as exactly one of:
   LOW
   MEDIUM
   HIGH
3. Use ONLY the information provided.
4. Do not invent financial conditions.
5. If there is insufficient information, clearly state that.
6. Give a short explanation.
7. Provide relevant evidence.
8. Give confidence between 0 and 1.

Consider factors such as:
- Annual turnover requirements
- Bid security
- Performance guarantees
- Payment terms
- Penalties
- Liquidated damages
- Contract value
- Financial eligibility
- Commercial obligations

IMPORTANT OUTPUT RULES:

Return ONLY a JSON ARRAY.

The "requirement" field MUST be a STRING.

Do NOT put an object inside "requirement".

Do NOT include:
category
mandatory
value
source_page

The output must have EXACTLY these fields:

requirement
risk_level
reason
evidence
confidence

Required format:

[
    {{
        "requirement": "The bidder must provide a performance guarantee of 10% of the contract value.",
        "risk_level": "MEDIUM",
        "reason": "The requirement creates a financial obligation for the bidder.",
        "evidence": "The tender requires a performance guarantee of 10% of the contract value.",
        "confidence": 0.90
    }}
]

Return ONLY the JSON array.
Do not use markdown.
Do not add explanations.
"""

    try:

        response = generate_response(prompt)

        cleaned = clean_json_response(response)

        data = json.loads(cleaned)

        if not isinstance(data, list):
            raise ValueError(
                "Commercial risk response must be a JSON array"
            )

        results = []

        for item in data:

            if not isinstance(item, dict):
                continue

            # -------------------------------------------------
            # Handle accidental nested requirement object
            # -------------------------------------------------

            requirement = item.get("requirement")

            if isinstance(requirement, dict):

                requirement = requirement.get(
                    "requirement_text",
                    ""
                )

            if not requirement:
                continue

            analysis = CommercialRiskAnalysis(
                requirement=str(requirement),
                risk_level=item.get(
                    "risk_level",
                    "MEDIUM"
                ),
                reason=str(
                    item.get(
                        "reason",
                        "Insufficient information provided."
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

            results.append(analysis)

        return results

    except (
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError
    ) as error:

        print(
            f"Could not parse commercial risk analysis: {error}"
        )

        return []