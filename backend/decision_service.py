
# backend/decision_service.py

def calculate_bid_decision(requirements, analyses):
    """
    Generate a conservative, evidence-aware bid recommendation.

    A mandatory GAP with sufficient confidence can trigger NO-BID.
    Missing or uncertain evidence triggers REVIEW REQUIRED.
    BID requires all requirements to be supported.
    """

    analysis_by_id = {
        item["requirement_id"]: item
        for item in analyses
        if isinstance(item, dict) and "requirement_id" in item
    }

    reasons = []
    requirement_results = []
    mandatory_gaps = []
    needs_review = False

    for requirement in requirements:
        result = analysis_by_id.get(requirement.id)

        if result is None:
            needs_review = True
            reasons.append(
                f"Requirement {requirement.id}: "
                "No capability analysis is available."
            )
            continue

        status = str(
            result.get("match_status", "REVIEW")
        ).upper()

        try:
            confidence = float(result.get("confidence", 0))
        except (TypeError, ValueError):
            confidence = 0.0

        raw_evidence = result.get("evidence")
        raw_reasoning = result.get("reasoning")

        evidence = (
            raw_evidence
            if isinstance(raw_evidence, str)
            else str(raw_evidence or "")
        )

        reasoning = (
            raw_reasoning
            if isinstance(raw_reasoning, str)
            else str(raw_reasoning or "")
        )

        mandatory = bool(requirement.mandatory)

        # Treat malformed or incomplete results as uncertain.
        if (
            status not in {"MATCH", "PARTIAL_MATCH", "GAP", "REVIEW"}
            or not 0 <= confidence <= 1
            or not reasoning.strip()
            or not evidence.strip()
        ):
            status = "REVIEW"

        try:
            score = float(result.get("score", 0.5))
        except (TypeError, ValueError):
            score = 0.5

        if not 0 <= score <= 1:
            score = 0.5

        item = {
            "requirement_id": requirement.id,
            "requirement_text": requirement.requirement_text,
            "mandatory": mandatory,
            "match_status": status,
            "score": score,
            "confidence": confidence,
            "reasoning": reasoning,
            "evidence": evidence,
            "source_page": requirement.source_page,
            "analysis_source": result.get("analysis_source", "llm"),
        }

        requirement_results.append(item)

        if (
            mandatory
            and status == "GAP"
            and confidence >= 0.70
        ):
            mandatory_gaps.append(item)
            reasons.append(
                f"Mandatory requirement {requirement.id} "
                "has been assessed as a gap with sufficient confidence."
            )

        elif status != "MATCH" or confidence < 0.70:
            needs_review = True
            reasons.append(
                f"Requirement {requirement.id} needs further review: "
                f"{reasoning or 'insufficient supporting evidence'}"
            )

    if mandatory_gaps:
        decision = "NO-BID"
        summary = (
            "One or more mandatory requirements have a confidently "
            "identified capability gap."
        )

    elif needs_review or len(requirement_results) != len(requirements):
        decision = "REVIEW REQUIRED"
        summary = (
            "Some requirements have uncertain, incomplete, or "
            "insufficiently supported assessments."
        )

    elif not requirements:
        decision = "REVIEW REQUIRED"
        summary = "No requirements are available to support a decision."

    else:
        decision = "BID"
        summary = (
            "All evaluated requirements have matching assessments "
            "with sufficient confidence and supporting evidence."
        )

    return {
        "decision": decision,
        "summary": summary,
        "total_requirements": len(requirements),
        "mandatory_gaps": len(mandatory_gaps),
        "requirements_requiring_review": sum(
            1
            for item in requirement_results
            if (
                item["match_status"] != "MATCH"
                or item["confidence"] < 0.70
            )
        ),
        "reasons": reasons,
        "requirement_results": requirement_results,
        "human_review_required": decision == "REVIEW REQUIRED",
        "fallback_requirements": sum(
            1
            for item in requirement_results
            if item["analysis_source"] == "rule_based_fallback"
        ),
    }

