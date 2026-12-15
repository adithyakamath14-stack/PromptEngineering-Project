"""Pydantic request/response models — one-to-one with SRS section 6 (v1.1). Change the SRS first."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Jurisdiction = Literal["ALL", "IN", "INTL"]
Category = Literal["ayush_regulatory", "patent", "trademark", "biodiversity_abs", "traditional_knowledge",
                   "drug_regulation", "food_cosmetic", "geographical_indication", "copyright", "design",
                   "plant_variety", "advertising_labelling", "international_ip"]
Mode = Literal["hybrid", "embedding", "tfidf"]
Ingredient = Annotated[str, Field(max_length=100)]
AnswerKey = Annotated[str, Field(max_length=40)]
AuditId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(None, max_length=200)
    type: str | None = Field(None, max_length=200)
    ingredients: list[Ingredient] | None = Field(None, max_length=30)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"question": "Do I need NBA approval before patenting an invention based on an Indian medicinal plant?",
         "jurisdiction": "IN", "mode": "hybrid", "top_k": 5,
         "consent_version": "the version returned by GET /privacy"}]})
    question: str = Field(..., min_length=1, max_length=1000)
    jurisdiction: Jurisdiction = "ALL"
    category: Category | None = None
    product: Product | None = None
    mode: Mode = "hybrid"
    top_k: int = Field(5, ge=1, le=10)
    language: Literal["en", "hi"] = "en"
    consent_version: str | None = Field(None, max_length=40)
    store_question: bool = False

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("question must not be blank")
        return v.strip()


class PassageSentence(BaseModel):
    text: str
    sent: bool                      # false: left out of the request to the model by pruning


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
    sentences: list[PassageSentence] | None = Field(default=None, exclude_if=lambda v: v is None)  # pruned only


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


class Tokens(BaseModel):
    prompt: int
    prompt_before_pruning: int


class CacheInfo(BaseModel):
    kind: Literal["semantic"]
    similarity: float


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
    tokens: Tokens | None = Field(default=None, exclude_if=lambda v: v is None)   # only with PRUNE_MODE=embed
    cache: CacheInfo | None = Field(default=None, exclude_if=lambda v: v is None)  # only on a semantic-cache hit
    audit_id: str | None = None


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [
        {"answers": {"use": "treat", "route": "no", "basis": "fraction"}}]})
    answers: dict[AnswerKey, AnswerKey] = Field(default_factory=dict, max_length=20)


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


class UploadLine(BaseModel):
    """A line of the user's own PDF."""
    page: int
    text: str


class Suggestion(BaseModel):
    option: str | None
    evidence: list[UploadLine]


class TopicToCheck(BaseModel):
    id: Literal["claims", "biological", "patent", "brand", "export"]
    title: str
    note: str
    evidence: list[UploadLine]
    statements: list[Statement]
    citations: list[Citation]
    notices: list[str]
    question: str
    jurisdiction: Jurisdiction
    category: Category | None


class AnalyzeResponse(BaseModel):
    pages: int
    suggestions: dict[str, Suggestion]
    topics: list[TopicToCheck]
    disclaimer: str


class ErrorResponse(BaseModel):
    error: str
    message: str


class LLMUnavailableResponse(ErrorResponse):
    """503: the answer could not be generated, but the retrieved passages are still returned (SRS section 6)."""
    citations: list[Citation]
    disclaimer: str
    escalation: Escalation | None = None
    pointers: list[Link] = []
    audit_id: str | None = None


class NoticeSection(BaseModel):
    heading: str
    items: list[str]


class NoticeText(BaseModel):
    title: str
    sections: list[NoticeSection]
    consent: str
    store: str


class NoticeLink(BaseModel):
    title: str
    url: str


class PrivacyNotice(BaseModel):
    version: str
    retention_days: int
    contact: str
    links: list[NoticeLink]
    text: dict[Literal["en", "hi"], NoticeText]


class EraseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[AuditId] = Field(..., min_length=1, max_length=100)


class Erased(BaseModel):
    erased: int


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
    notice: str = ""


class SiteLink(BaseModel):
    link_id: str
    title: str
    authority: str
    url: str
    topic: str
    note: str
