from typing import List


def calculate_overall_score(matches: List[dict]):

    if not matches:
        return {
            "overall_score": 0.0,
            "decision": "REVIEW",
            "reason": "No matching results available."
        }

    total_score = sum(
        match["score"]
        for match in matches
    )

    overall_score = total_score / len(matches)

    # Check mandatory requirement failures
    mandatory_gaps = [
        match
        for match in matches
        if match["mandatory"] and match["status"] == "GAP"
    ]

    # Decision logic
    if mandatory_gaps:
        decision = "NO-BID"

        reason = (
            f"{len(mandatory_gaps)} mandatory "
            "requirement(s) are not satisfied."
        )

    elif overall_score >= 0.80:
        decision = "BID"

        reason = (
            "Company capability strongly matches "
            "the tender requirements."
        )

    elif overall_score >= 0.50:
        decision = "REVIEW"

        reason = (
            "Partial capability match. "
            "Management review is required."
        )

    else:
        decision = "NO-BID"

        reason = (
            "Company capability does not sufficiently "
            "match the tender requirements."
        )

    return {
        "overall_score": round(overall_score, 2),
        "decision": decision,
        "reason": reason,
        "mandatory_gaps": len(mandatory_gaps)
    }