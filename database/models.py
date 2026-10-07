from sqlalchemy import Column, Integer, String, Text, Float, Boolean, ForeignKey
from .database import Base


class Tender(Base):
    __tablename__ = "tenders"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500))
    source = Column(String(200))
    file_name = Column(String(500))
    deadline = Column(String(100))
    status = Column(String(50))


class CompanyProfile(Base):
    __tablename__ = "company_profiles"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(200))
    years_of_experience = Column(Integer)
    annual_turnover = Column(Float)
    domains = Column(Text)
    certifications = Column(Text)
    completed_projects = Column(Text)

class CompanyProject(Base):
    __tablename__ = "company_projects"

    id = Column(Integer, primary_key=True, index=True)

    company_id = Column(
        Integer,
        ForeignKey("company_profiles.id")
    )

    project_name = Column(String(300))

    domain = Column(String(200))

    completion_year = Column(Integer)

    description = Column(Text)

class Requirement(Base):
    __tablename__ = "requirements"

    id = Column(Integer, primary_key=True, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"))
    requirement_type = Column(String(100))
    requirement_text = Column(Text)
    mandatory = Column(Boolean)
    source_page = Column(Integer)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id = Column(Integer, primary_key=True, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"))
    agent_name = Column(String(100))
    score = Column(Float)
    risk_level = Column(String(50))
    analysis_text = Column(Text)


class Decision(Base):
    __tablename__ = "decisions"

    id = Column(Integer, primary_key=True, index=True)
    tender_id = Column(Integer, ForeignKey("tenders.id"))
    decision = Column(String(50))
    confidence_score = Column(Float)
    reasoning = Column(Text)