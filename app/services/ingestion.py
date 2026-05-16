import asyncio
import uuid
from langchain_community.document_loaders import PyPDFLoader, WebBaseLoader, Docx2txtLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.models.document import Document, DocumentStatus, Chunk
from app.vector_store import get_collection
from app.config import settings
import structlog

log = structlog.get_logger()

embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small",
    openai_api_key=settings.openai_api_key,
)

splitter = RecursiveCharacterTextSplitter(
    chunk_size=settings.chunk_size,
    chunk_overlap=settings.chunk_overlap,
    length_function=len,
)


async def ingest_document(
    document_id: str, file_path: str | None, org_id: str, db: AsyncSession
) -> None:
    log.info("ingestion_start", document_id=document_id, org_id=org_id)
    try:
        result = await db.execute(select(Document).where(Document.id == document_id))
        doc = result.scalar_one_or_none()
        if not doc:
            raise ValueError(f"Document {document_id} not found")

        if doc.source_type == "pdf":
            loader = PyPDFLoader(file_path)
        elif doc.source_type == "docx":
            loader = Docx2txtLoader(file_path)
        elif doc.source_type == "url":
            loader = WebBaseLoader([doc.source_url])
        else:
            raise ValueError(f"Unsupported source type: {doc.source_type}")

        raw_docs = loader.load()
        chunks = splitter.split_documents(raw_docs)
        log.info("chunks_created", count=len(chunks), document_id=document_id)

        texts = [c.page_content for c in chunks]
        vectors = await embeddings.aembed_documents(texts)

        collection = await get_collection(org_id)
        chroma_ids = [str(uuid.uuid4()) for _ in chunks]
        metadatas = [
            {
                "document_id": document_id,
                "org_id": org_id,
                "page": c.metadata.get("page", 0),
            }
            for c in chunks
        ]

        await asyncio.to_thread(
            collection.add,
            ids=chroma_ids,
            embeddings=vectors,
            documents=texts,
            metadatas=metadatas,
        )

        db_chunks = [
            Chunk(
                id=str(uuid.uuid4()),
                document_id=document_id,
                chroma_id=cid,
                content=text,
                token_count=len(text.split()),
            )
            for cid, text in zip(chroma_ids, texts)
        ]
        db.add_all(db_chunks)

        await db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(status=DocumentStatus.ready, chunk_count=len(chunks))
        )
        await db.commit()
        log.info("ingestion_complete", document_id=document_id, chunks=len(chunks))

    except Exception as e:
        log.error("ingestion_failed", document_id=document_id, error=str(e))
        await db.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(status=DocumentStatus.failed, error_msg=str(e))
        )
        await db.commit()
        raise
