"""Routes used by the Streamlit text page and FastAPI's interactive docs."""
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from services.document_text import Document, DocumentError, MAX_CHARS, MAX_BYTES, read_document
from services.text_similarity import compare_documents

router = APIRouter(prefix="/api/v1/text", tags=["Text similarity"])


class TextPair(BaseModel):
    semantic: bool = Field(default=True, strict=True)
    document: str = Field(min_length=1, max_length=MAX_CHARS, strict=True)
    reference: str = Field(min_length=1, max_length=MAX_CHARS, strict=True)


def _compare(left, right, semantic):
    try:
        return compare_documents(left, right, semantic)
    except DocumentError as error:
        raise HTTPException(400, str(error)) from None


@router.post("/compare")
def compare_pasted_text(data: TextPair):
    return _compare(Document(data.document), Document(data.reference), data.semantic)


def _read(upload, label):
    try:
        return read_document(upload.filename, upload.file.read(MAX_BYTES + 1))
    except DocumentError as error:
        raise HTTPException(400, f"{label} — {error}") from None


@router.post("/compare-files")
def compare_uploaded_text(document: UploadFile = File(...), reference: UploadFile = File(...),
                          semantic: bool = Form(True)):
    return _compare(_read(document, "Your document"), _read(reference, "Reference"), semantic)
