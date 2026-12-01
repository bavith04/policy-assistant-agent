"""Question -> plan -> hybrid retrieval -> grounded, structured answer (or offline fallback)."""
import re

from app.config import CHAT_MODEL, NOT_FOUND, OPENAI_API_KEY, TOP_K, USE_LLM
from app.ingest import load_chunks
from app.retrieval import HybridRetriever, tokenize
from app.schemas import Answer, Chunk, Citation, QueryPlan

PLAN_PROMPT = """You plan searches over company policy documents.
Known departments: {departments}.
Return:
- search_query: the question rewritten as a precise search query
- department: one of the known departments if the question clearly belongs to it, otherwise null
- step_back_question: a broader question about the general policy behind the question
- alternate_queries: 3 differently worded versions of the question"""

ANSWER_PROMPT = f"""You are a company policy assistant. Answer ONLY from the provided context.
Rules:
1. Every fact must be cited with doc_name, version and page exactly as shown in the context headers,
   plus a short exact quote.
2. If different versions of the same policy disagree, set conflict_detected=true and explain what each
   version says in conflict_details (mention which version is newer). Never silently pick one.
3. If the context does not answer the question, set found=false, answer exactly "{NOT_FOUND}"
   and return no citations."""


def not_found() -> Answer:
    return Answer(answer=NOT_FOUND, citations=[], conflict_detected=False, conflict_details="", found=False)


def coverage(text: str, terms: set[str]) -> float:
    return len(terms & set(tokenize(text))) / len(terms)


def best_sentence(text: str, terms: set[str]) -> str:
    # Skip short heading lines like "2. Hotel Stay", then pick the sentence sharing the most query words
    body = " ".join(l for l in text.splitlines() if len(l) > 60 or l.rstrip().endswith((".", ":", ";")))
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", " ".join(body.split())) or [text]
    return max(sentences, key=lambda s: len(terms & set(tokenize(s))))


class PolicyAssistant:
    def __init__(self):
        self.reload()

    def reload(self) -> int:
        self.retriever = HybridRetriever(load_chunks())
        return len(self.retriever.chunks)

    def ask(self, question: str) -> tuple[Answer, str]:
        if USE_LLM:
            try:
                return self._llm_answer(question), "llm"
            except Exception as error:  # API down, quota, etc. -> still answer offline
                print(f"LLM failed, using offline fallback: {error}")
        return self._offline_answer(question), "offline"

    # ---------- LLM mode ----------
    def _structured(self, schema, system: str, user: str):
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(model=CHAT_MODEL, temperature=0, api_key=OPENAI_API_KEY)
        return llm.with_structured_output(schema, method="function_calling").invoke([("system", system), ("human", user)])

    def _llm_answer(self, question: str) -> Answer:
        departments = self.retriever.departments
        plan: QueryPlan = self._structured(QueryPlan, PLAN_PROMPT.format(departments=", ".join(departments)), question)
        department = next((d for d in departments if d.lower() == (plan.department or "").lower()), None)

        # RAG-Fusion over the original question, the rewrite, the step-back question and the variants
        queries = [question, plan.search_query, plan.step_back_question, *plan.alternate_queries[:3]]
        chunks = self.retriever.fused_search(queries, TOP_K, department)
        if len(chunks) < 2:  # department filter too narrow -> search everything
            chunks = self.retriever.fused_search(queries, TOP_K)
        if not chunks:
            return not_found()

        context = "\n\n".join(f"[{c.doc_name} | {c.version} | page {c.page}]\n{c.text}" for c in chunks)
        answer: Answer = self._structured(Answer, ANSWER_PROMPT, f"Question: {question}\n\nContext:\n{context}")
        if not answer.found:
            return not_found()

        # Guardrail: keep only citations that point to chunks we actually retrieved
        valid = {(c.doc_name.lower(), c.version.lower(), c.page) for c in chunks}
        answer.citations = [c for c in answer.citations if (c.doc_name.lower(), c.version.lower(), c.page) in valid]
        return answer

    # ---------- Offline mode (no API key): BM25 + extractive answer ----------
    def _offline_answer(self, question: str) -> Answer:
        terms = set(tokenize(question))
        hits = self.retriever.bm25_search(question, TOP_K)
        if not terms or not hits:
            return not_found()

        # Keep BM25 order, but drop chunks that miss most of the question's keywords (-> honest refusal)
        candidates = [(self.retriever.chunks[i], score) for i, score in hits
                      if coverage(self.retriever.chunks[i].text, terms) >= 0.5]
        if not candidates:
            return not_found()
        top: list[Chunk] = [c for c, score in candidates if score >= 0.5 * candidates[0][1]][:3]

        picks, seen = [], set()
        for chunk in top:  # one best sentence per document version
            if (chunk.doc_name, chunk.version) not in seen:
                seen.add((chunk.doc_name, chunk.version))
                picks.append((chunk, best_sentence(chunk.text, terms)))

        citations = [Citation(doc_name=c.doc_name, version=c.version, page=c.page, quote=s) for c, s in picks]
        conflict = self._version_conflict(picks)
        if conflict:
            return Answer(answer="The policy versions disagree. " + conflict, citations=citations,
                          conflict_detected=True, conflict_details=conflict, found=True)
        return Answer(answer=picks[0][1], citations=citations[:1], conflict_detected=False,
                      conflict_details="", found=True)

    @staticmethod
    def _version_conflict(picks: list[tuple[Chunk, str]]) -> str:
        """Conflict = two versions of the same document say the same sentence with different numbers."""
        def words(s):
            return set(tokenize(re.sub(r"\d[\d,]*", "", s)))

        for i, (a, sa) in enumerate(picks):
            for b, sb in picks[i + 1:]:
                same_doc = a.doc_name == b.doc_name and a.version != b.version
                similar = len(words(sa) & words(sb)) / max(1, len(words(sa) | words(sb))) >= 0.6
                if same_doc and similar and re.findall(r"\d[\d,]*", sa) != re.findall(r"\d[\d,]*", sb):
                    old, new = sorted([(a, sa), (b, sb)], key=lambda x: x[0].version)
                    return " | ".join(f"{c.doc_name} {c.version} (p.{c.page}): {s}" for c, s in (old, new))
        return ""
