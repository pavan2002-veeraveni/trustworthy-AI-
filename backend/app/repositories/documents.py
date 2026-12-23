from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.database.models import Document, DocumentChunk


def chunks_for_model(db: Session, model: str) -> list[DocumentChunk]:
    return list(db.scalars(select(DocumentChunk).options(joinedload(DocumentChunk.document))
                           .where(DocumentChunk.embedding_model == model)
                           .order_by(DocumentChunk.chunk_key)))


def get(db: Session, doc_id: str) -> Document | None:
    return db.get(Document, doc_id)


def by_slug(db: Session, slug: str) -> Document | None:
    return db.scalar(select(Document).where(Document.slug == slug))


def search(db: Session, q: str, offset: int, limit: int) -> tuple[list[Document], int]:
    query = select(Document)
    if q:
        query = query.where(Document.filename.icontains(q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.options(selectinload(Document.chunks))
                      .order_by(Document.filename).offset(offset).limit(limit))
    return list(rows), total or 0


def all_documents(db: Session) -> list[Document]:
    return list(db.scalars(select(Document).options(selectinload(Document.chunks))))
