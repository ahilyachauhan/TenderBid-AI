from agents.requirement_agent import extract_requirements
from backend.requirement_service import extract_and_save_requirements

from database.database import SessionLocal


# Test tender page
pages = [
    {
        "page_number": 1,
        "text": """
        The bidder must have at least 5 years of experience
        in construction projects.

        The bidder must have completed at least three similar
        projects during the last five years.

        The project must be completed within 12 months.
        """
    }
]


# Create database session
db = SessionLocal()


try:
    # Create a test tender ID
    from database import models

    tender = models.Tender(
        title="Requirement Database Test",
        source="test",
        file_name="test.pdf",
        status="test"
    )

    db.add(tender)
    db.commit()
    db.refresh(tender)

    print(f"Tender created with ID: {tender.id}")

    # Extract and save requirements
    requirements = extract_and_save_requirements(
        pages=pages,
        tender_id=tender.id,
        db=db
    )

    print(f"\nRequirements saved: {len(requirements)}")

    # Display saved requirements
    for requirement in requirements:
        print("\nRequirement:")
        print(f"ID: {requirement.id}")
        print(f"Category: {requirement.requirement_type}")
        print(f"Text: {requirement.requirement_text}")
        print(f"Mandatory: {requirement.mandatory}")
        print(f"Page: {requirement.source_page}")

finally:
    db.close()