from sqlalchemy.orm import Session

from agents.requirement_agent import extract_requirements
from database import models


def extract_and_save_requirements(
    pages: list[dict],
    tender_id: int,
    db: Session
):
    requirements = extract_requirements(pages)

    saved_requirements = []

    for requirement in requirements:

        db_requirement = models.Requirement(
            tender_id=tender_id,
            requirement_type=requirement.category,
            requirement_text=requirement.requirement_text,
            mandatory=requirement.mandatory,
            source_page=requirement.source_page
        )

        db.add(db_requirement)
        saved_requirements.append(db_requirement)

    db.commit()

    for requirement in saved_requirements:
        db.refresh(requirement)

    return saved_requirements