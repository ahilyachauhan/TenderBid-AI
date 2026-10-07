from sqlalchemy.orm import Session

from database import models


def create_company_profile(
    db: Session,
    company_name: str,
    years_of_experience: int,
    annual_turnover: float,
    domains: str,
    certifications: str,
    completed_projects: str
):
    company = models.CompanyProfile(
        company_name=company_name,
        years_of_experience=years_of_experience,
        annual_turnover=annual_turnover,
        domains=domains,
        certifications=certifications,
        completed_projects=completed_projects
    )

    db.add(company)
    db.commit()
    db.refresh(company)

    return company


def add_company_project(
    db: Session,
    company_id: int,
    project_name: str,
    domain: str,
    completion_year: int,
    description: str
):
    company = (
        db.query(models.CompanyProfile)
        .filter(models.CompanyProfile.id == company_id)
        .first()
    )

    if not company:
        raise ValueError("Company profile not found.")

    project = models.CompanyProject(
        company_id=company_id,
        project_name=project_name,
        domain=domain,
        completion_year=completion_year,
        description=description
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    return project