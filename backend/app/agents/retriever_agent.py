"""Retriever agent: chunk, embed, store and rank by cosine similarity."""
import numpy as np
from sqlalchemy.orm import Session

from app.core.errors import ProviderError
from app.database.models import Document, DocumentChunk
from app.repositories import documents as repo
from app.services.chunking import chunk_text
from app.services.llm import LLMProvider


def cosine_similarity(matrix: np.ndarray, query: np.ndarray) -> np.ndarray:
    denom = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
    return np.divide(matrix @ query, denom, out=np.zeros(len(matrix)), where=denom != 0)


class RetrieverAgent:
    def __init__(self, db: Session, provider: LLMProvider, chunk_size: int = 600):
        self.db, self.provider, self.chunk_size = db, provider, chunk_size

    def index(self, document: Document) -> Document:
        """(Re)build a document's chunks. A provider failure is recorded on the document."""
        document.chunks.clear()
        self.db.flush()
        pieces = chunk_text(document.slug, document.content, self.chunk_size)
        try:
            vectors = self.provider.embed([text for _, text in pieces])
        except ProviderError as exc:
            document.status, document.error = "failed", exc.message
        else:
            document.chunks.extend(
                DocumentChunk(chunk_key=key, position=i, text=text, embedding=vector,
                              embedding_model=self.provider.embedding_model)
                for i, ((key, text), vector) in enumerate(zip(pieces, vectors, strict=True)))
            document.status, document.error = "indexed", None
        self.db.commit()
        return document

    def retrieve(self, query: str, k: int = 4) -> list[dict]:
        chunks = repo.chunks_for_model(self.db, self.provider.embedding_model)
        if not chunks:
            return []
        matrix = np.array([c.embedding for c in chunks])
        scores = cosine_similarity(matrix, np.array(self.provider.embed([query])[0]))
        best = np.argsort(-scores, kind="stable")[:k]
        return [{"id": chunks[i].chunk_key, "text": chunks[i].text, "score": round(float(scores[i]), 4),
                 "document": chunks[i].document.filename} for i in best]
