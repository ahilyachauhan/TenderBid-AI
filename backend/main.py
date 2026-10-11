
from pathlib import Path
import uuid
import json
from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.capability_service import analyze_tender_capabilities
from backend.company_service import create_company_profile
from backend.decision_service import calculate_bid_decision
from backend.matching_service import match_requirements_to_company
from backend.requirement_service import extract_and_save_requirements

from database.database import Base, engine, SessionLocal
from database import models

from document_processing.pdf_processor import extract_text_from_pdf

from rag.chunker import create_chunks
from rag.embeddings import generate_embeddings
from rag.vector_store import create_collection, store_chunks


app = FastAPI(
    title="TenderBid AI API",
    description="AI-powered tender analysis and bid decision support",
    version="1.0.0",
)

# Allow the Next.js frontend to call the FastAPI backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Store uploaded documents relative to the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
UPLOAD_DIR = PROJECT_ROOT / "data" / "tenders"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.on_event("startup")
def startup():
    # Create missing tables and initialize the vector collection.
    Base.metadata.create_all(bind=engine)
    create_collection()


@app.get("/")
def home():
    return {
        "message": "TenderBid AI Backend is running",
        "version": "1.0.0",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/tenders")
def get_tenders(db: Session = Depends(get_db)):
    tenders = (
        db.query(models.Tender)
        .order_by(models.Tender.id.desc())
        .all()
    )

    result = []

    for tender in tenders:
        requirements_count = (
            db.query(models.Requirement)
            .filter(models.Requirement.tender_id == tender.id)
            .count()
        )

        result.append({
            "id": tender.id,
            "title": tender.title,
            "source": tender.source,
            "file_name": tender.file_name,
            "status": tender.status,
            "requirements_count": requirements_count,
        })

    return {
        "count": len(result),
        "tenders": result,
    }


@app.get("/tenders/{tender_id}")
def get_tender(
    tender_id: int,
    db: Session = Depends(get_db),
):
    tender = (
        db.query(models.Tender)
        .filter(models.Tender.id == tender_id)
        .first()
    )

    if tender is None:
        raise HTTPException(
            status_code=404,
            detail="Tender not found",
        )

    return {
        "id": tender.id,
        "title": tender.title,
        "source": tender.source,
        "file_name": tender.file_name,
        "status": tender.status,
    }


@app.get("/requirements/{tender_id}")
def get_requirements(
    tender_id: int,
    db: Session = Depends(get_db),
):
    tender = (
        db.query(models.Tender)
        .filter(models.Tender.id == tender_id)
        .first()
    )

    if tender is None:
        raise HTTPException(
            status_code=404,
            detail="Tender not found",
        )

    requirements = (
        db.query(models.Requirement)
        .filter(models.Requirement.tender_id == tender_id)
        .order_by(models.Requirement.id.asc())
        .all()
    )

    return {
        "tender_id": tender_id,
        "count": len(requirements),
        "requirements": [
            {
                "id": requirement.id,
                "category": requirement.requirement_type,
                "requirement_text": requirement.requirement_text,
                "mandatory": requirement.mandatory,
                "source_page": requirement.source_page,
            }
            for requirement in requirements
        ],
    }


@app.post("/company-profile")
def create_profile(
    company_name: str,
    years_of_experience: int,
    annual_turnover: float,
    domains: str,
    certifications: str,
    completed_projects: str,
    db: Session = Depends(get_db),
):
    company = create_company_profile(
        db=db,
        company_name=company_name,
        years_of_experience=years_of_experience,
        annual_turnover=annual_turnover,
        domains=domains,
        certifications=certifications,
        completed_projects=completed_projects,
    )

    return {
        "company_id": company.id,
        "company_name": company.company_name,
        "status": "company_profile_created",
    }


@app.get("/match/{tender_id}/{company_id}")
def match_tender_with_company(
    tender_id: int,
    company_id: int,
    db: Session = Depends(get_db),
):
    try:
        results = match_requirements_to_company(
            db=db,
            tender_id=tender_id,
            company_id=company_id,
        )

        return {
            "tender_id": tender_id,
            "company_id": company_id,
            "matches": results,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Matching failed: {error}",
        )


@app.get("/ai-match/{tender_id}/{company_id}")
def ai_match_tender_with_company(
    tender_id: int,
    company_id: int,
    db: Session = Depends(get_db),
):
    try:
        results = analyze_tender_capabilities(
            db=db,
            tender_id=tender_id,
            company_id=company_id,
        )

        return {
            "tender_id": tender_id,
            "company_id": company_id,
            "analysis": results,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"AI analysis failed: {error}",
        )


@app.get("/bid-decision/{tender_id}/{company_id}")
def get_bid_decision(
    tender_id: int,
    company_id: int,
    db: Session = Depends(get_db),
):
    # Verify that the tender exists.
    tender = (
        db.query(models.Tender)
        .filter(models.Tender.id == tender_id)
        .first()
    )

    if tender is None:
        raise HTTPException(
            status_code=404,
            detail="Tender not found.",
        )

    # Load requirements in a stable order.
    requirements = (
        db.query(models.Requirement)
        .filter(models.Requirement.tender_id == tender_id)
        .order_by(models.Requirement.id.asc())
        .all()
    )

    if not requirements:
        raise HTTPException(
            status_code=404,
            detail="No requirements found for this tender.",
        )

    try:
        # Reuse the existing AI capability analysis.
        analyses = analyze_tender_capabilities(
            db=db,
            tender_id=tender_id,
            company_id=company_id,
        )

        # Convert the analysis into a bid recommendation.
        decision_result = calculate_bid_decision(
            requirements=requirements,
            analyses=analyses,
        )

        return {
            "tender_id": tender_id,
            "tender_title": tender.title,
            "company_id": company_id,
            **decision_result,
        }

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Bid decision failed: {error}",
        )


@app.post("/upload-tender")
async def upload_tender(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed",
        )

    safe_filename = f"{uuid.uuid4().hex}.pdf"
    file_path = UPLOAD_DIR / safe_filename

    try:
        content = await file.read()

        if not content:
            raise HTTPException(
                status_code=400,
                detail="The uploaded PDF is empty",
            )

        with file_path.open("wb") as output_file:
            output_file.write(content)

        pages = extract_text_from_pdf(str(file_path))

        if not pages:
            raise HTTPException(
                status_code=422,
                detail="No readable text was extracted from the PDF",
            )

        tender = models.Tender(
            title=file.filename,
            source="uploaded",
            file_name=file.filename,
            status="processing",
        )

        db.add(tender)
        db.commit()
        db.refresh(tender)

        chunks = create_chunks(pages)
        texts = [chunk["text"] for chunk in chunks]

        if texts:
            embeddings = generate_embeddings(texts)
            store_chunks(chunks, embeddings, tender.id)

        requirements = extract_and_save_requirements(
            pages=pages,
            tender_id=tender.id,
            db=db,
        )

        tender.status = "processed"
        db.commit()

        return {
            "tender_id": tender.id,
            "filename": file.filename,
            "pages": len(pages),
            "chunks": len(chunks),
            "requirements": len(requirements),
            "status": "uploaded_indexed_and_analyzed",
        }

    except HTTPException:
        raise

    except Exception as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Tender processing failed: {str(error)}",
        )

    finally:
        await file.close()

