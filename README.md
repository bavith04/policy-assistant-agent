# Policy Assistant Agent

A RAG assistant that answers employee questions from company policy PDFs (HR, Leave, Expense, WFH, IT Security) with **page-level citations**, **flags conflicts between policy versions** instead of guessing, and **refuses honestly** when the answer isn't in the documents.

![Policy Assistant Agent Demo](docs/demo.png)

```
Q: What is the daily meal allowance on business travel?
⚠️ Version conflict: Expense Policy v1 (p.1) caps meals at INR 2,000/day, v2 (p.1) at INR 3,500/day.
Citations: Expense Policy · v1 · page 1   |   Expense Policy · v2 · page 1

Q: What is the pet insurance policy?
Not found in supplied policies.
```

## Features
- **Page-level citations**: every answer cites document, version and page, with a short quote.
- **Version-conflict detection**: if v1 and v2 disagree, both values are shown.
- **Honest refusal**: `"Not found in supplied policies."` for questions the documents don't cover.
- **Advanced retrieval**: hybrid search (BM25 + ChromaDB), query structuring, RAG-Fusion and step-back prompting.
- **Guardrails**: Pydantic structured output; citations are checked against the retrieved chunks.
- **Works offline**: with no API key, falls back to BM25 search + extractive answers.
- **Feedback loop**: every query and 👍/👎 is logged to SQLite.
- **Evaluation**: `eval.py` scores direct, paraphrased, conflicting and unanswerable questions.

## Architecture
```
PDFs ──► PyMuPDF (page by page) ──► RecursiveCharacterTextSplitter ──► chunks + {doc_name, department, version, page}
                                                                            │
                                         ┌──────────────────────────────────┴───────────┐
                                    BM25 (rank_bm25)                         ChromaDB (OpenAI embeddings)
                                         └───────────── Reciprocal Rank Fusion ─────────┘
Question ─► Query plan (gpt-4o-mini): rewrite + department filter + step-back question + 3 variants
         ─► RAG-Fusion: search every query, fuse rankings ─► top chunks
         ─► gpt-4o-mini + Pydantic schema ─► {answer, citations, conflict_detected, conflict_details, found}
         ─► citation guardrail ─► FastAPI ─► Streamlit UI        (no API key ─► BM25 extractive fallback)
```

| Layer | Tools |
|---|---|
| Ingestion & chunking | PyMuPDF, LangChain `RecursiveCharacterTextSplitter` |
| Retrieval | rank_bm25 + ChromaDB hybrid search, Reciprocal Rank Fusion, query structuring, RAG-Fusion, step-back prompting |
| LLM & guardrails | OpenAI `gpt-4o-mini` via `langchain-openai`, Pydantic structured output |
| Backend & storage | FastAPI, SQLite |
| Frontend | Streamlit |
| Evaluation | `eval/eval.py` |

### How retrieval works
1. **Query structuring**: the LLM rewrites the question into a search query and detects the department (e.g. `Finance`), which becomes a ChromaDB metadata filter.
2. **Step-back prompting**: it also writes a broader question ("What are the business travel expense rules?") to pull in general context.
3. **RAG-Fusion**: the original question, the rewrite, the step-back question and 3 variants are each searched with **hybrid search** (BM25 keywords + vector meaning). All rankings are merged with **Reciprocal Rank Fusion** (`score = Σ 1 / (60 + rank)`).
4. The top chunks go to `gpt-4o-mini` with strict rules (answer only from context, cite every fact, flag version conflicts, refuse if missing), and the reply is parsed into a Pydantic `Answer`.

## Quick start
```bash
git clone https://github.com/bavith04/policy-assistant-agent.git
cd policy-assistant-agent
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # add OPENAI_API_KEY, or leave empty for offline mode

python scripts/make_sample_pdfs.py                     # optional: regenerate the sample policies
uvicorn app.api:app --reload                           # backend on http://localhost:8000 (docs at /docs)
streamlit run ui/streamlit_app.py                      # UI in a second terminal
```

Name policy files `<Department>_<Doc-Name>_<version>.pdf`, e.g. `HR_Leave-Policy_v2.pdf`, so department and version are read from the file name. Add PDFs to `data/policies/` or upload them in the UI, then click **Ingest / re-index**.

## API
| Method | Endpoint | Body | Purpose |
|---|---|---|---|
| GET | `/health` | | Mode (`llm` / `offline`) and number of indexed chunks |
| POST | `/ingest` | optional PDF files (multipart) | Save uploads and rebuild the index |
| POST | `/query` | `{"question": "..."}` | Answer with citations, conflict flag and `query_id` |
| POST | `/feedback` | `{"query_id": 1, "helpful": true, "comment": ""}` | Store user feedback |

```bash
curl -X POST localhost:8000/query -H "Content-Type: application/json" \
     -d '{"question": "How many days of paid annual leave do employees get?"}'
```

## Evaluation
```bash
python -m eval.eval
```
Runs 18 questions in 4 groups (direct, paraphrased, conflicting, unanswerable). A question passes when `found` is correct, the expected document and page are cited, and `conflict_detected` matches. Results are saved to `eval/results.json`.

## Project structure
```
app/
  config.py      settings and paths
  schemas.py     Pydantic models (Chunk, Citation, Answer, QueryPlan, API models)
  ingest.py      PDF -> page-aware chunks with metadata
  retrieval.py   BM25 + ChromaDB hybrid search, RRF, RAG-Fusion
  assistant.py   query planning, grounded answers, guardrails, offline fallback
  db.py          SQLite query and feedback logs
  api.py         FastAPI endpoints
ui/streamlit_app.py
eval/            questions.json + eval.py
scripts/make_sample_pdfs.py
data/policies/   sample policy PDFs (with deliberate v1/v2 conflicts)
```
