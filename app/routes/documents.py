import uuid
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.document import Document
from app.schemas.document import DocumentOut, DocumentListOut
from app.vector_store import delete_document_vectors
from app.tasks.ingestion_task import process_document
from app.utils.file_utils import save_temp_file, validate_mime
import structlog

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1/documents", tags=["documents"])
ORG_ID = "default"  # Replace with JWT/API key middleware in production


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile | None = File(None),
    url: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
):
    if not file and not url:
        raise HTTPException(422, "Provide either a file upload or a URL")

    doc_id = str(uuid.uuid4())

    if file:
        src_type = validate_mime(file.content_type, file.filename)
        path = await save_temp_file(file)
        doc = Document(
            id=doc_id,
            org_id=ORG_ID,
            name=file.filename or doc_id,
            source_type=src_type,
        )
    else:
        doc = Document(
            id=doc_id,
            org_id=ORG_ID,
            name=url[:100],
            source_type="url",
            source_url=url,
        )
        path = None

    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    process_document.delay(doc_id, path, ORG_ID)
    log.info("document_upload_queued", document_id=doc_id, type=doc.source_type)
    return doc


@router.get("", response_model=list[DocumentListOut])
async def list_documents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Document)
        .where(Document.org_id == ORG_ID)
        .order_by(Document.created_at.desc())
    )
    return result.scalars().all()


@router.get("/{doc_id}", response_model=DocumentOut)
async def get_document(doc_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")
    return doc


@router.delete("/{doc_id}", status_code=204)
async def delete_document(doc_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Document).where(Document.id == doc_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(404, "Document not found")
    await delete_document_vectors(ORG_ID, doc_id)
    await db.delete(doc)
    await db.commit()
    log.info("document_deleted", document_id=doc_id)
