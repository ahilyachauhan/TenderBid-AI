from fastapi import FastAPI, UploadFile, File, Depends
from sqlalchemy.orm import Session

from rag.chunker import create_chunks
from rag.embeddings import generate_embeddings
from rag.vector_store import create_collection, store_chunks
from backend.capability_service import analyze_tender_capabilities
from database.database import Base, engine, SessionLocal
from database import models

from document_processing.pdf_processor import extract_text_from_pdf

from backend.requirement_service import extract_and_save_requirements
from backend.company_service import create_company_profile
from backend.matching_service import match_requirements_to_company

import os


app = FastAPI(title="TenderBid AI")


# Create database tables
Base.metadata.create_all(bind=engine)

# Create Qdrant collection
create_collection()


# Database session
def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# Home endpoint
@app.get("/")
def home():
    return {
        "message": "TenderBid AI Backend is running"
    }


# Health check
@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# Create company profile
@app.post("/company-profile")
def create_profile(
    company_name: str,
    years_of_experience: int,
    annual_turnover: float,
    domains: str,
    certifications: str,
    completed_projects: str,
    db: Session = Depends(get_db)
):
    company = create_company_profile(
        db=db,
        company_name=company_name,
        years_of_experience=years_of_experience,
        annual_turnover=annual_turnover,
        domains=domains,
        certifications=certifications,
        completed_projects=completed_projects
    )

    return {
        "company_id": company.id,
        "company_name": company.company_name,
        "status": "company_profile_created"
    }


# Match tender requirements with company capabilities
@app.get("/match/{tender_id}/{company_id}")
def match_tender_with_company(
    tender_id: int,
    company_id: int,
    db: Session = Depends(get_db)
):
    try:
        results = match_requirements_to_company(
            db=db,
            tender_id=tender_id,
            company_id=company_id
        )

        return {
            "tender_id": tender_id,
            "company_id": company_id,
            "matches": results
        }

    except ValueError as error:
        return {
            "error": str(error)
        }
# AI-powered capability analysis
@app.get("/ai-match/{tender_id}/{company_id}")
def ai_match_tender_with_company(
    tender_id: int,
    company_id: int,
    db: Session = Depends(get_db)
):
    try:

        results = analyze_tender_capabilities(
            db=db,
            tender_id=tender_id,
            company_id=company_id
        )

        return {
            "tender_id": tender_id,
            "company_id": company_id,
            "analysis": results
        }

    except ValueError as error:

        return {
            "error": str(error)
        }

# Upload tender PDF
@app.post("/upload-tender")
async def upload_tender(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    # Check PDF
    if not file.filename.lower().endswith(".pdf"):
        return {
            "error": "Only PDF files are allowed"
        }

    # Create upload directory
    upload_directory = "data/tenders"

    os.makedirs(
        upload_directory,
        exist_ok=True
    )

    # PDF path
    file_path = os.path.join(
        upload_directory,
        file.filename
    )

    # Read uploaded file
    file_content = await file.read()

    # Save PDF
    with open(file_path, "wb") as f:
        f.write(file_content)

    # Extract text from PDF
    pages = extract_text_from_pdf(file_path)

    # Create tender record in PostgreSQL
    tender = models.Tender(
        title=file.filename,
        source="uploaded",
        file_name=file.filename,
        status="uploaded"
    )

    db.add(tender)

    db.commit()

    db.refresh(tender)

    # Create chunks from extracted text
    chunks = create_chunks(pages)

    # Get chunk text
    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    # Generate embeddings
    embeddings = generate_embeddings(texts)

    # Store chunks + embeddings in Qdrant
    store_chunks(
        chunks,
        embeddings,
        tender.id
    )

    # Extract and save tender requirements
    requirements = extract_and_save_requirements(
        pages=pages,
        tender_id=tender.id,
        db=db
    )

    # Final response
    return {
        "tender_id": tender.id,
        "filename": file.filename,
        "pages": len(pages),
        "chunks": len(chunks),
        "requirements": len(requirements),
        "status": "uploaded_indexed_and_analyzed"
    }