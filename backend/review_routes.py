"""Pairwise copyright review. All analysis uses the submitted bytes, never remote pages."""
import base64
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import PureWindowsPath
import unicodedata
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from services.document_text import MAX_BYTES, read_document
from services.image_similarity import MAX_FILE_BYTES, compare_images
from services.text_similarity import compare_documents
from services.review_pdf import render_pdf

router = APIRouter(prefix="/api/v1/copyright", tags=["Copyright review"])
DISCLAIMER = ("This comparison covers the two supplied items only. It cannot establish ownership, "
              "permission, the direction of reuse or copyright infringement.")


class SourceNotes(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(default="", max_length=140)
    creator: str = Field(default="", max_length=100)
    url: str = Field(default="", max_length=300)
    credit: Literal["Not checked", "Credit visible", "Credit not found"] = "Not checked"
    permission: Literal["Unknown", "Permission reported", "Licence reported", "No record supplied"] = "Unknown"
    notes: str = Field(default="", max_length=500)

    @field_validator("title", "creator", "url", "notes")
    @classmethod
    def validate_text(cls, value):
        if any(unicodedata.category(c) in ("Cc", "Cf", "Cs") and c not in "\r\n\t" for c in value):
            raise ValueError("Remove hidden control characters.")
        return value

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        if value:
            parts = urlsplit(value)
            if (parts.scheme.lower() not in ("https","http") or not parts.hostname
                or parts.username is not None or parts.port == 0
                or any(c.isspace() or c in "?#\\" for c in value)):
                raise ValueError("Use an HTTP or HTTPS source URL without credentials, queries or fragments.")
        return value


def _notes(raw):
    if len(raw) > 6000:
        raise HTTPException(400, "Shorten the source details.")
    try:
        return SourceNotes.model_validate_json(raw).model_dump()
    except ValidationError as exc:
        field = exc.errors(include_input=False)[0]["loc"]
        if field and field[0] == "url":
            raise HTTPException(400, "Use a valid HTTP or HTTPS source link without credentials, query parameters or fragments.") from None
        raise HTTPException(400, "Check the source details and field lengths.") from None


def _item(file, limit, role):
    content = file.file.read(limit + 1)
    if not content:
        raise HTTPException(400, f"{role} is empty.")
    if len(content) > limit:
        raise HTTPException(400, f"{role} exceeds the {limit // (1024*1024)} MiB limit.")
    name = PureWindowsPath(file.filename or "unnamed").name
    name = "".join(c for c in name if not unicodedata.category(c).startswith("C"))
    if len(name) > 125:
        name = name[:84] + "..." + name[-36:]
    return {"role": role, "name": name or "unnamed", "size": len(content),
            "sha256": sha256(content).hexdigest()}, content


def _checklist(kind, notes, result):
    if kind == "text":
        first = ("Check the shared wording against the source, including quotation marks and citations."
                 if result["passage_count"] else
                 "Inspect the texts directly. Short passages, paraphrases and scanned content may be missed.")
    elif result["verdict"] == "Inconclusive":
        first = "The images have too little detail for a decision. Inspect both originals manually."
    elif result["is_match"]:
        first = "Inspect the visible overlap. A shared logo or template can explain a match."
    else:
        first = "Check for crops, heavy edits and additional sources before closing this review."
    credit = {"Not checked": "Look for an author credit and a reference to the original source.",
              "Credit visible": "Compare the reported credit with the source and its author.",
              "Credit not found": "Check captions and accompanying material for any missing attribution."}
    permission = ("Check the reported terms and record which uses they cover."
                  if notes["permission"] in ("Permission reported", "Licence reported")
                  else "Locate a licence or a permission record for the intended use.")
    return [first, credit[notes["credit"]], permission]


@router.post("/review")
def review(response: Response, kind: Literal["text", "image"] = Form(...),
           submission: UploadFile = File(...), reference: UploadFile = File(...),
           source_details: str = Form("{}")):
    """Return one locally generated evidence record and its base64 PDF."""
    notes = _notes(source_details)
    limit = MAX_BYTES if kind == "text" else MAX_FILE_BYTES
    left, raw_a = _item(submission, limit, "Submission")
    right, raw_b = _item(reference, limit, "Reference")
    try:
        if kind == "text":
            result = compare_documents(read_document(left["name"], raw_a),
                                       read_document(right["name"], raw_b))
            # Keep coverage for the entire pair while showing only a few excerpts.
            result["warnings"] = [w for w in result["warnings"] if "longest examples are shown" not in w]
            title = ("Same word sequence" if result["same_word_sequence"] else
                     "Shared phrases found" if result["passage_count"] else "No shared five-word phrase")
        else:
            # The image engine's 'original' key names the first upload, not a claim of authorship.
            result = compare_images(raw_a, raw_b)
            title = result["verdict"]
    except ValueError as error:
        raise HTTPException(400, str(error)) from None

    record = {"review_id": uuid4().hex[:12].upper(),
              "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "kind": kind, "summary": title, "inputs": [left, right],
              "source_details": notes, "source_verified": False, "comparison": result,
              "next_checks": _checklist(kind, notes, result), "limitations": DISCLAIMER}
    pdf = render_pdf(record, (raw_a,raw_b) if kind == "image" else None)
    response.headers["Cache-Control"] = "no-store"
    return {"analysis_status": "success", "record": record,
            "pdf_base64": base64.b64encode(pdf).decode("ascii")}
