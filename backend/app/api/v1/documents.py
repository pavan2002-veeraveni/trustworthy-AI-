from fastapi import APIRouter, Depends, Response, UploadFile

from app.api.deps import Config, CurrentUser, Db, Limited, Llm, Paging, require_roles
from app.core.errors import NotFound
from app.repositories import documents as repo
from app.repositories.generation import row
from app.schemas.api import envelope
from app.services.documents import ingest, seed_corpus

router = APIRouter(prefix="/documents", tags=["documents"])
CanWrite = Depends(require_roles("admin", "developer"))
AdminOnly = Depends(require_roles("admin"))


def summary(doc) -> dict:
    return {**row(doc, "content"), "chunk_count": len(doc.chunks), "size": len(doc.content),
            "embedding_model": doc.chunks[0].embedding_model if doc.chunks else None}


@router.post("/upload", status_code=201, dependencies=[Limited, CanWrite])
def upload(file: UploadFile, db: Db, provider: Llm, settings: Config):
    data = file.file.read(settings.max_upload_bytes + 1)  # never read more than the limit
    return envelope(summary(ingest(db, provider, settings, file.filename or "", data)))


@router.post("/seed", dependencies=[Limited, CanWrite])
def seed(db: Db, provider: Llm, settings: Config):
    return envelope({"indexed": seed_corpus(db, provider, settings)})


@router.get("")
def list_documents(db: Db, paging: Paging, _user: CurrentUser):
    rows, total = repo.search(db, paging.q, paging.offset, paging.size)
    return envelope([summary(d) for d in rows], **paging.meta(total))


@router.get("/{document_id}")
def get_document(document_id: str, db: Db, _user: CurrentUser):
    doc = repo.get(db, document_id)
    if not doc:
        raise NotFound("Document not found")
    chunks = [{"id": c.chunk_key, "text": c.text} for c in doc.chunks]
    return envelope({**summary(doc), "content": doc.content, "chunks": chunks})


@router.delete("/{document_id}", status_code=204, dependencies=[AdminOnly])
def delete_document(document_id: str, db: Db):
    doc = repo.get(db, document_id)
    if not doc:
        raise NotFound("Document not found")
    db.delete(doc)
    db.commit()
    return Response(status_code=204)
