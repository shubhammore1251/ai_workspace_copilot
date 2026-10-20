from pydantic import BaseModel, Field


class RetrievalRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    candidate_k: int = Field(default=12, ge=1, le=100)
    result_k: int = Field(default=6, ge=1, le=30)
    max_context_chars: int = Field(default=12000, ge=100, le=50000)


class RetrievalSource(BaseModel):
    file_id: str
    filename: str
    location: str
    citation: str
    score: float
    retrieval_method: str


class RetrievalResult(BaseModel):
    content: str
    metadata: dict
    score: float
    rank: int
    retrieval_method: str


class RetrievalResponse(BaseModel):
    query: str
    results: list[RetrievalResult]
    context: str
    sources: list[RetrievalSource]
    retrieval: list[str]
