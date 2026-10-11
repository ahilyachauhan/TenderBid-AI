
import json
import time
from sqlalchemy.orm import Session

from database.models import Requirement, CompanyProfile
from backend.llm_service import generate_response
from backend.matching_service import match_single_requirement


BATCH_SIZE = 3

BATCH_FAILED_REASONING = (
    "Batch analysis failed. Human review is required."
)

ALLOWED_STATUSES = {
    "MATCH",
    "PARTIAL_MATCH",
    "GAP",
    "REVIEW",
}


def analyze_requirement_batch(
    requirements: list,
    company_profile: dict,
) -> list[dict]:
    """
    Analyze a small batch of tender requirements.
    Invalid or missing results are marked REVIEW.
    """

    if not requirements:
        return []

    requirement_payload = [
        {
            "requirement_id": req.id,
            "requirement_text": req.requirement_text,
            "mandatory": req.mandatory,
        }
        for req in requirements
    ]

    prompt = f"""
You are an enterprise bid decision analyst.

Compare each tender requirement against the company profile.
Do not invent information. Missing evidence is not proof of a gap.

COMPANY PROFILE:
{json.dumps(company_profile, ensure_ascii=False)}

TENDER REQUIREMENTS:
{json.dumps(requirement_payload, ensure_ascii=False)}

Return exactly one result for every input requirement.
Preserve each requirement_id exactly.

Allowed match_status values:
MATCH, PARTIAL_MATCH, GAP, REVIEW

MATCH: documented information clearly satisfies the requirement.
PARTIAL_MATCH: some aspects appear satisfied but evidence is incomplete.
GAP: available evidence clearly demonstrates non-compliance.
REVIEW: evidence is insufficient for a reliable conclusion.

Do not treat missing information as proof of a gap.
Evidence must use only the supplied company profile.
Do not invent certifications, experience, projects, or financial figures.
Score and confidence must be numbers between 0 and 1.

Return ONLY a valid JSON object in this format:
{{
  "results": [
    {{
      "requirement_id": 123,
      "match_status": "REVIEW",
      "score": 0.5,
      "reasoning": "Explain the comparison.",
      "evidence": "",
      "confidence": 0.5
    }}
  ]
}}
"""

    start_time = time.monotonic()

    try:
        print(
            f"[CAPABILITY] Starting batch with "
            f"{len(requirements)} requirement(s)."
        )

        response = generate_response(prompt)
        data = json.loads(response)

        if not isinstance(data, dict):
            raise ValueError("LLM response must be a JSON object.")

        items = data.get("results")

        if not isinstance(items, list):
            raise ValueError("'results' must be a list.")

        expected_ids = {req.id for req in requirements}
        results_by_id = {}

        for item in items:
            if not isinstance(item, dict):
                continue

            try:
                requirement_id = int(item["requirement_id"])
                score = float(item["score"])
                confidence = float(item["confidence"])
                status = item["match_status"]

                if requirement_id not in expected_ids:
                    continue

                if requirement_id in results_by_id:
                    continue

                if status not in ALLOWED_STATUSES:
                    continue

                if not 0 <= score <= 1:
                    continue

                if not 0 <= confidence <= 1:
                    continue

                reasoning = str(item.get("reasoning", "")).strip()
                evidence = str(item.get("evidence", "")).strip()

                if not reasoning:
                    continue

                results_by_id[requirement_id] = {
                    "requirement_id": requirement_id,
                    "match_status": status,
                    "score": score,
                    "reasoning": reasoning,
                    "evidence": evidence,
                    "confidence": confidence,
                }

            except (KeyError, TypeError, ValueError):
                continue

        output = []

        for req in requirements:
            result = results_by_id.get(req.id)

            if result is None:
                result = {
                    "requirement_id": req.id,
                    "match_status": "REVIEW",
                    "score": 0.5,
                    "reasoning": (
                        "No valid result was returned for this "
                        "requirement. Human review is required."
                    ),
                    "evidence": "",
                    "confidence": 0.0,
                }

            output.append(result)

        print(
            f"[CAPABILITY] Batch finished in "
            f"{time.monotonic() - start_time:.1f}s; "
            f"{len(results_by_id)}/{len(requirements)} valid result(s)."
        )

        return output

    except Exception as error:
        print(
            f"[CAPABILITY] Batch failed after "
            f"{time.monotonic() - start_time:.1f}s: "
            f"{type(error).__name__}: {error}"
        )

        return [
            {
                "requirement_id": req.id,
                "match_status": "REVIEW",
                "score": 0.5,
                "reasoning": BATCH_FAILED_REASONING,
                "evidence": "",
                "confidence": 0.0,
            }
            for req in requirements
        ]


def is_failed_result(result: dict) -> bool:
    return (
        result["match_status"] == "REVIEW"
        and result["confidence"] == 0.0
        and result["reasoning"] == BATCH_FAILED_REASONING
    )


def rule_based_result(requirement, company) -> dict:
    """
    Fallback used when no LLM provider could analyze
    the requirement. Confidence stays below the decision
    threshold so it never drives BID/NO-BID on its own.
    """

    rule = match_single_requirement(requirement, company)

    return {
        "requirement_id": requirement.id,
        "match_status": rule["status"],
        "score": rule["score"],
        "reasoning": (
            "AI analysis was unavailable; a rule-based "
            "fallback was used. " + rule["reason"]
        ),
        "evidence": rule["reason"],
        "confidence": 0.5 if rule["status"] != "REVIEW" else 0.0,
        "analysis_source": "rule_based_fallback",
    }


def analyze_tender_capabilities(
    db: Session,
    tender_id: int,
    company_id: int,
):
    """Analyze tender requirements against a company profile."""

    company = (
        db.query(CompanyProfile)
        .filter(CompanyProfile.id == company_id)
        .first()
    )

    if not company:
        raise ValueError("Company profile not found.")

    requirements = (
        db.query(Requirement)
        .filter(Requirement.tender_id == tender_id)
        .order_by(Requirement.id.asc())
        .all()
    )

    if not requirements:
        raise ValueError("No requirements found for this tender.")

    company_profile = {
        "company_name": company.company_name,
        "years_of_experience": company.years_of_experience,
        "annual_turnover": company.annual_turnover,
        "domains": company.domains,
        "certifications": company.certifications,
        "completed_projects": company.completed_projects,
    }

    results = []

    total = len(requirements)

    # Once every provider has failed, stop calling the LLM for the
    # remaining batches; each call would wait through all provider
    # timeouts again and the HTTP request would take minutes.
    llm_unavailable = False

    for start in range(0, total, BATCH_SIZE):
        batch = requirements[start:start + BATCH_SIZE]

        if llm_unavailable:
            results.extend(
                rule_based_result(req, company) for req in batch
            )
            continue

        print(
            f"[CAPABILITY] Processing requirements "
            f"{start + 1}-{start + len(batch)} of {total}."
        )

        batch_results = analyze_requirement_batch(
            batch,
            company_profile,
        )

        # Retry a failed batch individually if it contains
        # more than one requirement.
        failed_ids = {
            result["requirement_id"]
            for result in batch_results
            if is_failed_result(result)
        }

        if failed_ids and len(batch) > 1:
            print(
                f"[CAPABILITY] Retrying {len(failed_ids)} "
                "failed requirement(s) individually."
            )

            replacement_results = {}

            for req in batch:
                if req.id not in failed_ids:
                    continue

                replacement = analyze_requirement_batch(
                    [req],
                    company_profile,
                )[0]

                # A single-requirement failure means every provider
                # failed; retrying the rest would only add timeouts.
                if is_failed_result(replacement):
                    break

                replacement_results[req.id] = replacement

            batch_results = [
                replacement_results.get(
                    result["requirement_id"],
                    result,
                )
                for result in batch_results
            ]

        # Anything still unanalyzed falls back to rule-based matching.
        still_failed = {
            result["requirement_id"]
            for result in batch_results
            if is_failed_result(result)
        }

        if still_failed:
            if still_failed == {req.id for req in batch}:
                llm_unavailable = True
                print(
                    "[CAPABILITY] LLM providers unavailable; using "
                    "rule-based fallback for remaining requirements."
                )

            fallback_by_id = {
                req.id: rule_based_result(req, company)
                for req in batch
                if req.id in still_failed
            }

            batch_results = [
                fallback_by_id.get(result["requirement_id"], result)
                for result in batch_results
            ]

        results.extend(
            {"analysis_source": "llm", **result}
            for result in batch_results
        )

    print(
        f"[CAPABILITY] Analysis finished: "
        f"{len(results)} requirement result(s)."
    )

    return results
