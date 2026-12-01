from typing import Optional

from pydantic import BaseModel, Field


class Chunk(BaseModel):
    id: str
    text: str
    doc_name: str
    department: str
    version: str
    page: int


class Citation(BaseModel):
    doc_name: str
    version: str
    page: int
    quote: str = Field(description="Short exact quote from the context that supports the answer")


class Answer(BaseModel):
    answer: str
    citations: list[Citation]
    conflict_detected: bool = Field(description="True if different versions of a policy disagree")
    conflict_details: str = Field(description="What each version says, or empty string")
    found: bool = Field(description="False if the context does not contain the answer")


class QueryPlan(BaseModel):
    """Query structuring + inputs for RAG-Fusion and step-back prompting."""
    search_query: str = Field(description="The question rewritten as a precise search query")
    department: Optional[str] = Field(description="One of the known departments, or null if unclear")
    step_back_question: str = Field(description="A broader question about the underlying policy")
    alternate_queries: list[str] = Field(description="3 differently worded versions of the question")


class QueryRequest(BaseModel):
    question: str


class QueryResponse(Answer):
    query_id: int
    mode: str  # "llm" or "offline"


class FeedbackRequest(BaseModel):
    query_id: int
    helpful: bool
    comment: str = ""
