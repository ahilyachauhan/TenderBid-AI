import json
from pydantic import BaseModel, field_validator

from backend.llm_service import generate_response


class DecisionAnalysis(BaseModel):
    decision: str
    overall_score: float
    confidence: float
    reason: str
    key_risks: list[str]
    mandatory_gaps: list[str]

    @field_validator("decision")
    @classmethod
    def validate_decision(cls, value):
        value = value.upper().strip()

        if value not in {"BID", "NO-BID", "REVIEW"}:
            raise ValueError(
                "decision must be BID, NO-BID, or REVIEW"
            )

        return value

    @field_validator("overall_score", "confidence")
    @classmethod
    def validate_score(cls, value):
        if not 0 <= value <= 1:
            raise ValueError(
                "Score must be between 0 and 1"
            )

        return value


def clean_json_response(response: str) -> str:
    """
    Remove Markdown JSON code fences.
    """

    response = response.strip()

    if response.startswith("```json"):
        response = response[7:]

    elif response.startswith("```"):
        response = response[3:]

    if response.endswith("```"):
        response = response[:-3]

    return response.strip()


def make_bid_decision(
    eligibility_results,
    technical_results,
    commercial_results,
    schedule_results
):

    prompt = f"""
You are a senior enterprise bid/no-bid decision agent.

Evaluate the following analyses and recommend whether the company
should BID, NO-BID, or REVIEW the tender.

ELIGIBILITY ANALYSIS:
{json.dumps([r.model_dump() for r in eligibility_results], indent=2)}

TECHNICAL ANALYSIS:
{json.dumps([r.model_dump() for r in technical_results], indent=2)}

COMMERCIAL RISK ANALYSIS:
{json.dumps([r.model_dump() for r in commercial_results], indent=2)}

SCHEDULE ANALYSIS:
{json.dumps([r.model_dump() for r in schedule_results], indent=2)}

Decision rules:

1. If a critical mandatory eligibility requirement is not satisfied,
   strongly consider NO-BID.
2. If there are major technical capability gaps, consider NO-BID.
3. HIGH commercial risks should reduce the overall score.
4. If schedule feasibility is unclear, consider REVIEW rather than
   assuming it is feasible.
5. Do not invent missing information.
6. Use REVIEW when available evidence is insufficient for a confident
   BID or NO-BID decision.
7. The overall score must be between 0 and 1.
8. Confidence must be between 0 and 1.
9. Explain the decision using the provided evidence.

IMPORTANT OUTPUT RULES:

Return ONLY valid JSON.

The decision must be exactly one of:

BID
NO-BID
REVIEW

The output must contain exactly these fields:

decision
overall_score
confidence
reason
key_risks
mandatory_gaps

key_risks must be a JSON array of strings.

mandatory_gaps must be a JSON array of strings.

Required format:

{{
    "decision": "BID",
    "overall_score": 0.82,
    "confidence": 0.90,
    "reason": "The company satisfies the major requirements.",
    "key_risks": [
        "Schedule feasibility requires further validation"
    ],
    "mandatory_gaps": []
}}

Do not use Markdown.
Do not add explanations outside the JSON.
"""

    try:

        response = generate_response(prompt)

        cleaned = clean_json_response(response)

        data = json.loads(cleaned)

        if not isinstance(data, dict):
            raise ValueError(
                "Decision response must be a JSON object"
            )

        result = DecisionAnalysis(
            decision=data["decision"],
            overall_score=float(data["overall_score"]),
            confidence=float(data["confidence"]),
            reason=str(data["reason"]),
            key_risks=data.get("key_risks", []),
            mandatory_gaps=data.get("mandatory_gaps", [])
        )

        return result

    except (
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError
    ) as error:

        print(
            f"Could not parse decision analysis: {error}"
        )

        return None