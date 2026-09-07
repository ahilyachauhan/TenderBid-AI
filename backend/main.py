from fastapi import FastAPI

from database.database import Base, engine
from database import models

app = FastAPI(title="TenderBid AI")


@app.get("/")
def home():
    return {
        "message": "TenderBid AI Backend is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
    