"""Load policy PDFs page by page and split them into chunks that keep their metadata."""
import re
from pathlib import Path

import fitz  # PyMuPDF
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import CHUNK_OVERLAP, CHUNK_SIZE, POLICY_DIR
from app.schemas import Chunk

# File names follow: <Department>_<Doc-Name>_<version>.pdf, e.g. HR_Leave-Policy_v2.pdf
FILENAME = re.compile(r"^(?P<department>[^_]+)_(?P<name>.+)_(?P<version>v\d+)$", re.IGNORECASE)


def parse_filename(path: Path) -> dict:
    match = FILENAME.match(path.stem)
    if not match:
        return {"doc_name": path.stem, "department": "General", "version": "v1"}
    return {
        "doc_name": match["name"].replace("-", " "),
        "department": match["department"],
        "version": match["version"].lower(),
    }


def load_chunks(folder: Path = POLICY_DIR) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    for pdf in sorted(folder.glob("*.pdf")):
        meta = parse_filename(pdf)
        with fitz.open(pdf) as doc:
            for page_no, page in enumerate(doc, start=1):
                for i, text in enumerate(splitter.split_text(page.get_text())):
                    chunks.append(Chunk(id=f"{pdf.stem}-p{page_no}-{i}", text=text.strip(), page=page_no, **meta))
    return chunks
