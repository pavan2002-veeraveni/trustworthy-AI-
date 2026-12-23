"""Safe TXT ingestion. Uploaded bytes are never written to disk or executed."""
import re
from pathlib import PurePosixPath

from sqlalchemy.orm import Session

from app.agents.retriever_agent import RetrieverAgent
from app.core.config import Settings
from app.core.errors import AppError, Conflict, TooLarge
from app.database.models import Document
from app.repositories import documents as repo
from app.services.llm import LLMProvider


def slugify(filename: str) -> str:
    stem = PurePosixPath(filename.replace("\\", "/")).name.rsplit(".", 1)[0]
    return re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")[:90]


def ingest(db: Session, provider: LLMProvider, settings: Settings, filename: str, data: bytes) -> Document:
    name = PurePosixPath((filename or "").replace("\\", "/")).name[:120]
    if not name.lower().endswith(".txt"):
        raise AppError("Only .txt files are accepted")
    if len(data) > settings.max_upload_bytes:
        raise TooLarge(f"File exceeds {settings.max_upload_bytes} bytes")
    try:
        text = data.decode("utf-8-sig").replace("\r\n", "\n").strip()
    except UnicodeDecodeError as exc:
        raise AppError("File must be UTF-8 text") from exc
    if not text or "\x00" in text:
        raise AppError("File is empty or not plain text")
    slug = slugify(name)
    if not slug:
        raise AppError("File name must contain letters or digits")
    if repo.by_slug(db, slug):
        raise Conflict(f"A document named '{slug}' already exists")
    document = Document(slug=slug, filename=name, content=text)
    db.add(document)
    db.commit()
    return RetrieverAgent(db, provider, settings.chunk_size).index(document)


def seed_corpus(db: Session, provider: LLMProvider, settings: Settings) -> int:
    """Index every corpus/*.txt that is not yet indexed with the active embedding model."""
    changed = 0
    for path in sorted(settings.corpus_dir.glob("*.txt")):
        existing = repo.by_slug(db, slugify(path.name))
        if existing is None:
            ingest(db, provider, settings, path.name, path.read_bytes())
            changed += 1
        elif not existing.chunks or existing.chunks[0].embedding_model != provider.embedding_model:
            RetrieverAgent(db, provider, settings.chunk_size).index(existing)
            changed += 1
    return changed
