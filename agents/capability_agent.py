
import time

from pydantic import BaseModel

from backend.llm_service import extract_json, generate_response


class CapabilityMatch(BaseModel):
    requirement_id: int
    match_status: str
    score: float
    reasoning: str
    evidence: str
    confidence: float


def parse_json_response(response: str) -> dict:
    return extract_json(response)


def analyze_capability_match(
    requirement_id: int,
    requirement_text: str,
    mandatory: bool,
    company_profile: dict,
):
    start_time = time.monotonic()

    prompt = f"""
You are an enterprise bid decision analyst.
Compare ONE tender requirement against the company's
documented capabilities. Do not invent information.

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

Allowed match_status values:
MATCH, PARTIAL_MATCH, GAP, REVIEW

Use MATCH only when evidence clearly satisfies the requirement.
Use PARTIAL_MATCH when evidence is incomplete.
Use GAP only when available information demonstrates non-compliance.
Use REVIEW when evidence is insufficient.

Do not treat missing information as proof of a gap.
Score and confidence must be between 0.0 and 1.0.

Return ONLY one valid JSON object:
{{
  "requirement_id": {requirement_id},
  "match_status": "REVIEW",
  "score": 0.5,
  "reasoning": "Explain the comparison.",
  "evidence": "Evidence from the company profile or empty string.",
  "confidence": 0.5
}}
"""

    try:
        print(f"[MATCH] Starting requirement {requirement_id}")

        response = generate_response(prompt)
        data = parse_json_response(response)
        data["requirement_id"] = requirement_id

        result = CapabilityMatch(**data)

        allowed_statuses = {
            "MATCH", "PARTIAL_MATCH", "GAP", "REVIEW"
        }

        if result.match_status not in allowed_statuses:
            raise ValueError(
                f"Unsupported match_status: {result.match_status}"
            )

        print(
            f"[MATCH] Requirement {requirement_id} completed "
            f"in {time.monotonic() - start_time:.1f}s"
        )
        return result

    except Exception as error:
        print(
            f"[MATCH] Requirement {requirement_id} failed after "
            f"{time.monotonic() - start_time:.1f}s: "
            f"{type(error).__name__}: {error}"
        )

        return CapabilityMatch(
            requirement_id=requirement_id,
            match_status="REVIEW",
            score=0.5,
            reasoning=(
                "The requirement could not be reliably analyzed. "
                "Human review is required."
            ),
            evidence="",
            confidence=0.0,
        )
