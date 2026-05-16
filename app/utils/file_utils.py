import tempfile
import os
from fastapi import HTTPException, UploadFile
import aiofiles
import structlog

log = structlog.get_logger()

ALLOWED_MIME_TYPES = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/msword": "docx",
    "text/plain": "txt",
}

ALLOWED_EXTENSIONS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".doc": "docx",
    ".txt": "txt",
}

MAX_FILE_SIZE_MB = 50


def validate_mime(content_type: str | None, filename: str | None = None) -> str:
    if content_type in ALLOWED_MIME_TYPES:
        return ALLOWED_MIME_TYPES[content_type]

    if not content_type or content_type == "application/octet-stream":
        extension = os.path.splitext(filename or "")[1].lower()
        if extension in ALLOWED_EXTENSIONS:
            return ALLOWED_EXTENSIONS[extension]

    raise HTTPException(
        status_code=415,
        detail=f"Unsupported file type: {content_type or 'unknown'}. Allowed: PDF, DOCX, TXT",
    )


async def save_temp_file(upload: UploadFile) -> str:
    suffix = os.path.splitext(upload.filename or "file")[1] or ".bin"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        content = await upload.read()
        size_mb = len(content) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            raise HTTPException(
                status_code=413,
                detail=f"File too large ({size_mb:.1f} MB). Max: {MAX_FILE_SIZE_MB} MB",
            )
        async with aiofiles.open(tmp.name, "wb") as f:
            await f.write(content)
        log.info("temp_file_saved", path=tmp.name, size_mb=round(size_mb, 2))
        return tmp.name
    except HTTPException:
        os.unlink(tmp.name)
        raise
    except Exception as e:
        os.unlink(tmp.name)
        raise RuntimeError(f"Failed to save file: {e}") from e


def cleanup_temp_file(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.unlink(path)
            log.debug("temp_file_removed", path=path)
    except Exception as e:
        log.warning("temp_file_cleanup_failed", path=path, error=str(e))
