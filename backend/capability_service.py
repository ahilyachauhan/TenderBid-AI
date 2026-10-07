from sqlalchemy.orm import Session

from database.models import Requirement, CompanyProfile
from agents.capability_agent import analyze_capability_match


def analyze_tender_capabilities(
    db: Session,
    tender_id: int,
    company_id: int
):
    # Get company
    company = (
        db.query(CompanyProfile)
        .filter(CompanyProfile.id == company_id)
        .first()
    )

    if not company:
        raise ValueError("Company profile not found.")

    # Get tender requirements
    requirements = (
        db.query(Requirement)
        .filter(Requirement.tender_id == tender_id)
        .all()
    )

    if not requirements:
        raise ValueError(
            "No requirements found for this tender."
        )

    # Convert company profile to dictionary
    company_profile = {
        "company_name": company.company_name,
        "years_of_experience": company.years_of_experience,
        "annual_turnover": company.annual_turnover,
        "domains": company.domains,
        "certifications": company.certifications,
        "completed_projects": company.completed_projects
    }

    results = []

    # Analyze every requirement
    for requirement in requirements:

        result = analyze_capability_match(
            requirement_id=requirement.id,
            requirement_text=requirement.requirement_text,
            mandatory=requirement.mandatory,
            company_profile=company_profile
        )

        results.append(
            result.model_dump()
        )

    return results