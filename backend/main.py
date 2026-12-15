"""
FastAPI application for Speaker Confidence Assessment.

Endpoints
---------
GET  /              — liveness probe & basic info
GET  /api/info      — backend + model info (best_model, metrics, labels)
GET  /api/lexicon   — the low/high confidence word lists
POST /api/predict   — hybrid ML + rule-based confidence score

Run locally:
    uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from scorer import available_lexicon, model_info, score_text

app = FastAPI(
    title="Speaker Confidence Assessment API",
    description=(
        "Hybrid NLP backend that predicts how confident a speaker sounds "
        "based on text. Combines a TF-IDF classifier trained on the "
        "Conf_Text_Labels corpus with a curated hedging / booster lexicon."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------
# Schemas
# --------------------------------------------------------------------
class PredictRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=10000,
                      description="Raw text whose speaker confidence is to be assessed.")

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        # Whitespace-only input used to return HTTP 200 with an "error" field.
        if not v.strip():
            raise ValueError("text must contain at least one non-space character")
        return v


# --------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------
@app.get("/")
def root():
    return {
        "name": "Speaker Confidence Assessment API",
        "version": "1.0.0",
        "endpoints": ["/api/info", "/api/lexicon", "/api/predict"],
    }


@app.get("/api/info")
def info():
    return model_info()


@app.get("/api/lexicon")
def lexicon():
    return available_lexicon()


@app.post("/api/predict")
def predict(payload: PredictRequest):
    return score_text(payload.text)
