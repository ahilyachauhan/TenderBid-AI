import json
from typing import List
from pydantic import BaseModel

from backend.llm_service import generate_response


class TechnicalAnalysis(BaseModel):
    requirement: str
    satisfied: bool | None
    reason: str
    evidence: str
    confidence: float


def analyze_technical(
    requirements: List[dict],
    company_profile: dict
):
    prompt = f"""
You are an enterprise tender technical analysis agent.

Compare the tender's technical requirements with the
company's capabilities, domains, certifications, and
previous projects.

TENDER REQUIREMENTS:
{json.dumps(requirements, indent=2)}

COMPANY PROFILE:
{json.dumps(company_profile, indent=2)}

For every technical requirement:

1. Determine whether the company satisfies it.
2. Use ONLY the information provided.
3. Do not invent capabilities or experience.
4. If there is insufficient information, set "satisfied" to null.
5. Give a short explanation.
6. Provide the relevant company information as evidence.
7. Give confidence between 0 and 1.

Return ONLY a JSON array.

Required format:

[
    {{
        "requirement": "exact tender requirement",
        "satisfied": true,
        "reason": "Short explanation",
        "evidence": "Relevant company information",
        "confidence": 0.95
    }}
]
"""

    response = generate_response(prompt)

    try:
        data = json.loads(response)

        results = []

        for item in data:
            results.append(
                TechnicalAnalysis(
                    requirement=item["requirement"],
                    satisfied=item.get("satisfied"),
                    reason=item["reason"],
                    evidence=item["evidence"],
                    confidence=item.get("confidence", 0.0)
                )
            )

        return results

    except (json.JSONDecodeError, KeyError, TypeError) as error:
        print(f"Could not parse technical analysis: {error}")
        return []