from sqlalchemy.orm import Session
import re

from database.models import Requirement, CompanyProfile
from backend.company_matching import count_similar_recent_projects


def calculate_experience_match(
    requirement_text: str,
    company_experience: int
):
    """
    Check whether the company's experience
    satisfies the tender requirement.
    """

    text = requirement_text.lower()

    match = re.search(
        r"(\d+)\s*(?:years|year)",
        text
    )

    if not match:
        return {
            "match": None,
            "score": 0.5,
            "reason": "Experience requirement could not be quantified."
        }

    required_years = int(match.group(1))

    if company_experience >= required_years:
        return {
            "match": True,
            "score": 1.0,
            "reason": (
                f"Required experience: {required_years} years. "
                f"Company experience: {company_experience} years."
            )
        }

    return {
        "match": False,
        "score": 0.0,
        "reason": (
            f"Required experience: {required_years} years. "
            f"Company experience: {company_experience} years."
        )
    }


def calculate_project_match(
    requirement_text: str,
    completed_projects: str
):
    """
    Check whether the company has completed
    the required number of similar projects.
    """

    text = requirement_text.lower()

    count_match = re.search(
        r"(?:at least|minimum of)\s+(\d+)",
        text
    )

    if not count_match:
        return {
            "match": None,
            "score": 0.5,
            "reason": "Project-count requirement could not be quantified."
        }

    required_count = int(count_match.group(1))

    # Determine the required domain from common tender terms
    required_domain = None

    domain_keywords = [
        "construction",
        "infrastructure",
        "highway",
        "bridge",
        "railway",
        "metro",
        "engineering",
        "manufacturing",
        "software",
        "it"
    ]

    for keyword in domain_keywords:
        if keyword in text:
            required_domain = keyword
            break

    # Determine recency requirement
    year_window_match = re.search(
        r"last\s+(\d+)\s+years?",
        text
    )

    minimum_year = None

    if year_window_match:
        years_window = int(year_window_match.group(1))

        from datetime import datetime

        current_year = datetime.now().year
        minimum_year = current_year - years_window

    result = count_similar_recent_projects(
        completed_projects=completed_projects,
        required_count=required_count,
        required_domain=required_domain,
        minimum_year=minimum_year
    )

    if result["match"]:
        return {
            "match": True,
            "score": 1.0,
            "reason": (
                f"Required similar projects: {required_count}. "
                f"Matching company projects: "
                f"{result['matching_projects']}."
            ),
            "projects": result["projects"]
        }

    return {
        "match": False,
        "score": 0.0,
        "reason": (
            f"Required similar projects: {required_count}. "
            f"Matching company projects: "
            f"{result['matching_projects']}."
        ),
        "projects": result["projects"]
    }


def calculate_domain_match(
    requirement_text: str,
    company_domains: str
):
    """
    Check whether the company domain appears
    relevant to the requirement.
    """

    requirement_words = set(
        requirement_text.lower().split()
    )

    company_words = set(
        company_domains.lower()
        .replace(",", " ")
        .split()
    )

    common_words = requirement_words.intersection(
        company_words
    )

    meaningful_words = [
        word
        for word in common_words
        if len(word) > 4
    ]

    if meaningful_words:
        return {
            "match": True,
            "score": 1.0,
            "reason": (
                "Relevant domain keywords found: "
                + ", ".join(meaningful_words)
            )
        }

    return {
        "match": None,
        "score": 0.5,
        "reason": "No clear domain match could be established."
    }


def match_requirements_to_company(
    db: Session,
    tender_id: int,
    company_id: int
):
    """
    Compare tender requirements against
    company capabilities.
    """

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
        .all()
    )

    if not requirements:
        raise ValueError(
            "No requirements found for this tender."
        )

    return [
        match_single_requirement(requirement, company)
        for requirement in requirements
    ]


def match_single_requirement(requirement, company):
    """
    Rule-based comparison of one requirement against
    a company profile. Also used as the LLM fallback.
    """

    requirement_text = requirement.requirement_text or ""
    text = requirement_text.lower()

    # Project requirement
    if (
        "completed" in text
        and "project" in text
    ):
        project_result = calculate_project_match(
            requirement_text,
            company.completed_projects or ""
        )

        return {
            "requirement_id": requirement.id,
            "category": requirement.requirement_type,
            "requirement": requirement_text,
            "mandatory": requirement.mandatory,
            "status": (
                "MATCH"
                if project_result["match"] is True
                else "GAP"
                if project_result["match"] is False
                else "REVIEW"
            ),
            "score": project_result["score"],
            "reason": project_result["reason"],
            "project_analysis": project_result
        }

    # Experience requirement
    experience_result = calculate_experience_match(
        requirement_text,
        company.years_of_experience or 0
    )

    # Domain requirement
    domain_result = calculate_domain_match(
        requirement_text,
        company.domains or ""
    )

    scores = [
        experience_result["score"],
        domain_result["score"]
    ]

    score = sum(scores) / len(scores)

    if score >= 0.8:
        status = "MATCH"

    elif score >= 0.5:
        status = "REVIEW"

    else:
        status = "GAP"

    return {
        "requirement_id": requirement.id,
        "category": requirement.requirement_type,
        "requirement": requirement_text,
        "mandatory": requirement.mandatory,
        "status": status,
        "score": round(score, 2),
        "reason": " ".join([
            experience_result["reason"],
            domain_result["reason"],
        ]),
        "experience_analysis": experience_result,
        "domain_analysis": domain_result
    }