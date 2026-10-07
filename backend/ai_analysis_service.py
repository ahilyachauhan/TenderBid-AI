from sqlalchemy.orm import Session

from database.models import Requirement, CompanyProfile, CompanyProject

from agents.eligibility_agent import analyze_eligibility
from agents.technical_agent import analyze_technical
from agents.commercial_risk_agent import analyze_commercial_risk
from agents.schedule_agent import analyze_schedule
from agents.decision_agent import make_bid_decision


def run_ai_analysis(
    db: Session,
    tender_id: int,
    company_id: int
):
    # Get company profile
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
        raise ValueError("No requirements found for this tender.")

    # Convert requirements to dictionaries
    requirement_data = []

    for requirement in requirements:
        requirement_data.append({
            "id": requirement.id,
            "category": requirement.requirement_type,
            "requirement": requirement.requirement_text,
            "mandatory": requirement.mandatory,
            "source_page": requirement.source_page
        })

    # Get company projects
    projects = (
        db.query(CompanyProject)
        .filter(CompanyProject.company_id == company_id)
        .all()
    )

    project_data = []

    for project in projects:
        project_data.append({
            "project_name": project.project_name,
            "domain": project.domain,
            "completion_year": project.completion_year,
            "description": project.description
        })

    # Build company information
    company_data = {
        "company_name": company.company_name,
        "years_of_experience": company.years_of_experience,
        "annual_turnover": company.annual_turnover,
        "domains": company.domains,
        "certifications": company.certifications,
        "completed_projects": company.completed_projects,
        "projects": project_data
    }

    # Separate requirements by category
    eligibility_requirements = [
        r for r in requirement_data
        if r["category"].lower() == "eligibility"
    ]

    technical_requirements = [
        r for r in requirement_data
        if r["category"].lower() == "technical"
    ]

    commercial_requirements = [
        r for r in requirement_data
        if r["category"].lower() == "commercial"
    ]

    schedule_requirements = [
        r for r in requirement_data
        if r["category"].lower() == "schedule"
    ]

    # Run AI agents
    eligibility_results = analyze_eligibility(
        eligibility_requirements,
        company_data
    )

    technical_results = analyze_technical(
        technical_requirements,
        company_data
    )

    commercial_results = analyze_commercial_risk(
        commercial_requirements,
        company_data
    )

    schedule_results = analyze_schedule(
        schedule_requirements,
        company_data
    )

    # Final decision
    decision = make_bid_decision(
        eligibility_results,
        technical_results,
        commercial_results,
        schedule_results
    )

    return {
        "tender_id": tender_id,
        "company_id": company_id,
        "eligibility_analysis": eligibility_results,
        "technical_analysis": technical_results,
        "commercial_risk_analysis": commercial_results,
        "schedule_analysis": schedule_results,
        "decision": decision
    }