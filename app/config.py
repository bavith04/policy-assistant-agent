import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
POLICY_DIR = ROOT / "data" / "policies"
CHROMA_DIR = ROOT / "data" / "chroma"
DB_PATH = ROOT / "data" / "app.db"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
USE_LLM = bool(OPENAI_API_KEY)  # no key -> offline BM25 mode

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
TOP_K = 6
NOT_FOUND = "Not found in supplied policies."
