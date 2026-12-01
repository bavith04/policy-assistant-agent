"""FastAPI backend: /ingest, /query, /feedback."""
from fastapi import FastAPI, File, HTTPException, UploadFile

from app import db
from app.assistant import PolicyAssistant
from app.config import POLICY_DIR, USE_LLM
from app.schemas import FeedbackRequest, QueryRequest, QueryResponse

app = FastAPI(title="Policy Assistant Agent")
assistant = PolicyAssistant()


@app.get("/health")
def health():
    return {"status": "ok", "mode": "llm" if USE_LLM else "offline", "chunks": len(assistant.retriever.chunks)}


@app.post("/ingest")
async def ingest(files: list[UploadFile] = File(default=[])):
    """Optionally upload PDFs, then rebuild the index from data/policies."""
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    for file in files:
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(400, f"{file.filename} is not a PDF")
        (POLICY_DIR / file.filename).write_bytes(await file.read())
    return {"chunks_indexed": assistant.reload(), "departments": assistant.retriever.departments}


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    if not request.question.strip():
        raise HTTPException(400, "Question is empty")
    answer, mode = assistant.ask(request.question)
    query_id = db.log_query(request.question, answer.answer, answer.found, answer.conflict_detected, mode)
    return QueryResponse(**answer.model_dump(), query_id=query_id, mode=mode)


@app.post("/feedback")
def feedback(request: FeedbackRequest):
    db.save_feedback(request.query_id, request.helpful, request.comment)
    return {"status": "saved"}
