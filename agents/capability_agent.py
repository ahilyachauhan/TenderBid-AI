import json
from pydantic import BaseModel

from backend.llm_service import generate_response


class CapabilityMatch(BaseModel):
    requirement_id: int
    match_status: str
    score: float
    reasoning: str
    evidence: str
    confidence: float


def analyze_capability_match(
    requirement_id: int,
    requirement_text: str,
    mandatory: bool,
    company_profile: dict
):
    prompt = f"""
You are an enterprise bid decision analyst.

Your task is to compare ONE tender requirement
against a company's capabilities.

Do NOT invent information.

TENDER REQUIREMENT:
{requirement_text}

MANDATORY:
{mandatory}

COMPANY PROFILE:
Company Name: {company_profile.get("company_name")}
Years of Experience: {company_profile.get("years_of_experience")}
Annual Turnover: {company_profile.get("annual_turnover")}
Domains: {company_profile.get("domains")}
Certifications: {company_profile.get("certifications")}
Completed Projects: {company_profile.get("completed_projects")}

Determine whether the company can satisfy the requirement.

Allowed match_status values:

MATCH
PARTIAL_MATCH
GAP
REVIEW

Rules:

MATCH:
The available company information clearly satisfies the requirement.

PARTIAL_MATCH:
The company appears to satisfy part of the requirement,
but some evidence is missing.

GAP:
The company clearly does not satisfy the requirement.

REVIEW:
There is insufficient information to make a reliable decision.

Score:
0.0 = complete gap
0.5 = partial/uncertain
1.0 = clear match

Confidence must be between 0 and 1.

Evidence must contain only information from the
company profile.

Return ONLY valid JSON.

Format:

{{
    "requirement_id": {requirement_id},
    "match_status": "MATCH",
    "score": 1.0,
    "reasoning": "Explain the comparison.",
    "evidence": "Relevant company information.",
    "confidence": 0.95
}}
"""

    response = generate_response(prompt)

    try:
        data = json.loads(response)

        return CapabilityMatch(**data)

    except (json.JSONDecodeError, ValueError, TypeError) as error:

        print(
            f"Capability analysis failed for "
            f"requirement {requirement_id}: {error}"
        )

        return CapabilityMatch(
            requirement_id=requirement_id,
            match_status="REVIEW",
            score=0.5,
            reasoning="Unable to reliably analyze the requirement.",
            evidence="",
            confidence=0.0
        )