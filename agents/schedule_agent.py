import json
from typing import List
from pydantic import BaseModel

from backend.llm_service import generate_response


class ScheduleAnalysis(BaseModel):
    requirement: str
    feasible: bool | None
    reason: str
    evidence: str
    confidence: float


def analyze_schedule(
    requirements: List[dict],
    company_profile: dict
):
    prompt = f"""
You are an enterprise tender schedule feasibility analysis agent.

Analyze the tender's schedule and timeline requirements
and determine whether the company appears capable of
meeting them.

TENDER REQUIREMENTS:
{json.dumps(requirements, indent=2)}

COMPANY PROFILE:
{json.dumps(company_profile, indent=2)}

For every schedule requirement:

1. Determine whether the requirement appears feasible.
2. Use ONLY the information provided.
3. Do not invent project capacity or resources.
4. If there is insufficient information, set "feasible" to null.
5. Give a short explanation.
6. Provide the relevant evidence.
7. Give confidence between 0 and 1.

Consider:
- Project completion deadline
- Contract duration
- Mobilization period
- Delivery milestones
- Implementation timeline
- Required response/submission dates

Return ONLY a JSON array.

Required format:

[
    {{
        "requirement": "exact tender requirement",
        "feasible": true,
        "reason": "Short explanation",
        "evidence": "Relevant evidence",
        "confidence": 0.90
    }}
]
"""

    response = generate_response(prompt)

    try:
        data = json.loads(response)

        results = []

        for item in data:
            analysis = ScheduleAnalysis(
                requirement=item["requirement"],
                feasible=item.get("feasible"),
                reason=item["reason"],
                evidence=item["evidence"],
                confidence=item.get("confidence", 0.0)
            )

            results.append(analysis)

        return results

    except (json.JSONDecodeError, KeyError, TypeError) as error:
        print(f"Could not parse schedule analysis: {error}")
        return []