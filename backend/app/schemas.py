"""Pydantic request/response models — one-to-one with SRS section 6 (v1.1). Change the SRS first."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Jurisdiction = Literal["ALL", "IN", "INTL"]
Category = Literal["ayush_regulatory", "patent", "trademark", "biodiversity_abs", "traditional_knowledge",
                   "drug_regulation", "food_cosmetic", "geographical_indication", "copyright", "design",
                   "plant_variety", "advertising_labelling", "international_ip"]
Mode = Literal["hybrid", "embedding", "tfidf"]


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(None, max_length=200)
    type: str | None = Field(None, max_length=200)
    ingredients: list[str] | None = Field(None, max_length=30)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"question": "Do I need NBA approval before patenting an invention based on an Indian medicinal plant?",
         "jurisdiction": "IN", "mode": "hybrid", "top_k": 5}]})
    question: str = Field(..., min_length=1, max_length=1000)
    jurisdiction: Jurisdiction = "ALL"
    category: Category | None = None
    product: Product | None = None
    mode: Mode = "hybrid"
    top_k: int = Field(5, ge=1, le=10)
    language: Literal["en", "hi"] = "en"

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank")
        return v.strip()


class Citation(BaseModel):
    doc_id: str
    title: str
    authority: str
    jurisdiction: str
    date: str
    page: int
    section: str = ""
    snippet: str
    url: str
    score: float | None = None


class Link(BaseModel):
    link_id: str
    title: str
    authority: str
    url: str
    note: str


class Confidence(BaseModel):
    level: Literal["high", "medium", "low"]
    reason: str
    note: str


class Escalation(BaseModel):
    message: str
    links: list[Link]


class AskResponse(BaseModel):
    answer: str
    sufficient_evidence: bool
    citations: list[Citation]
    disclaimer: str
    latency_ms: int
    mode: Mode
    confidence: Confidence | None = None
    escalation: Escalation | None = None
    pointers: list[Link] = []
    language: Literal["en", "hi"] = "en"
    question_en: str | None = None
    answer_en: str | None = None
    translation_notice: str | None = None


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"answers": {"use": "treat", "route": "no", "basis": "fraction"}}]})
    answers: dict[str, str] = Field(default_factory=dict, max_length=20)


class Option(BaseModel):
    id: str
    label: str


class Question(BaseModel):
    id: str
    text: str
    help: str
    options: list[Option]


class Statement(BaseModel):
    topic: Literal["definition", "requirements", "ip", "abs", "duty", "form", "benefit"]
    text: str
    doc_id: str
    page: int


class GuidedResponse(BaseModel):
    """Reply of /classify and /abs."""
    status: Literal["need_more", "classified", "checklist", "cannot_determine"]
    next_question: Question | None
    category: Option | None
    statements: list[Statement]
    citations: list[Citation]
    notices: list[str]
    reason: str
    disclaimer: str
    escalation: "Escalation | None" = None
    pointers: "list[Link]" = []


class ErrorResponse(BaseModel):
    error: str
    message: str


class LLMUnavailableResponse(ErrorResponse):
    """503: the answer could not be generated, but the retrieved passages are still returned (SRS section 6)."""
    citations: list[Citation]
    disclaimer: str
    escalation: Escalation | None = None
    pointers: list[Link] = []


class Health(BaseModel):
    status: str
    chunks: int
    documents: int


class Source(BaseModel):
    doc_id: str
    title: str
    authority: str
    jurisdiction: str
    category: str
    doc_type: str
    date: str
    official_url: str
    notes: str
