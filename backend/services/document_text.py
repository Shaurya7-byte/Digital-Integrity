"""Local, bounded text extraction for the two-document comparison tool."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from defusedxml import ElementTree
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 120_000
MAX_PAGES = 40
DOCX_XML_BYTES = 8 * 1024 * 1024


class DocumentError(ValueError):
    """A user-facing error with no uploaded content or private paths."""


@dataclass
class Document:
    text: str
    kind: str = "paste"
    warnings: tuple[str, ...] = ()


def _pdf(raw):
    if not raw.startswith(b"%PDF-"):
        raise DocumentError("Choose a valid PDF file.")
    reader = PdfReader(BytesIO(raw), strict=False)
    if reader.is_encrypted:
        raise DocumentError("Password-protected PDFs cannot be read. Export an unlocked copy.")
    if len(reader.pages) > MAX_PAGES:
        raise DocumentError(f"Use a PDF with at most {MAX_PAGES} pages.")
    extracted, skipped = [], []
    size = 0
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if not text.strip():
            skipped.append(str(page_number))
            continue
        size += len(text)
        if size > MAX_CHARS:
            raise DocumentError("Too much text. Use a shorter excerpt.")
        extracted.append(text.strip())
    if not extracted:
        raise DocumentError("No readable PDF text. Scanned pages need OCR before comparison.")
    warnings = ["Check PDF reading order, especially in columns. Image text is excluded."]
    if skipped:
        warnings.append("No readable text on pages " + ", ".join(skipped) + ".")
    return Document("\n\n".join(extracted), "pdf", tuple(warnings))


def _docx(raw):
    # Read only the document body. Never extract ZIP paths or follow linked resources.
    with ZipFile(BytesIO(raw)) as archive:
        if len(archive.infolist()) > 2048:
            raise DocumentError("This Word file has too many parts. Export it as TXT.")
        if archive.namelist().count("word/document.xml") != 1:
            raise DocumentError("Choose a valid DOCX document.")
        part = archive.getinfo("word/document.xml")
        if part.file_size > DOCX_XML_BYTES:
            raise DocumentError("This Word document is too large. Use a shorter excerpt.")
        with archive.open(part) as stream:
            xml = stream.read(DOCX_XML_BYTES + 1)
    if len(xml) > DOCX_XML_BYTES:
        raise DocumentError("This Word document is too large. Use a shorter excerpt.")
    root = ElementTree.fromstring(xml, forbid_dtd=True)
    namespaces = ("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}",
                  "{http://purl.oclc.org/ooxml/wordprocessingml/main}")
    prefix = next((ns for ns in namespaces if root.tag == ns + "document"), None)
    if prefix is None or (body := root.find(prefix + "body")) is None:
        raise DocumentError("This file has no readable Word document body.")
    # Traverse once in reading order, including paragraphs nested inside table cells.
    pieces = []
    for element in body.iter():
        if element.tag == prefix + "p":
            pieces.append("\n\n")
        elif element.tag == prefix + "t":
            pieces.append(element.text or "")
        elif element.tag in (prefix + "tab", prefix + "br", prefix + "cr"):
            pieces.append(" ")
    text = "".join(pieces).strip()
    if not text:
        raise DocumentError("No readable text in the Word document body.")
    return Document(text, "docx", ("Only the Word body is read, including table text. Headers, footnotes and images are excluded.",))


def read_document(name, raw):
    """Extract the named format. Generic file names are sufficient."""
    if not raw:
        raise DocumentError("The uploaded file is empty.")
    if len(raw) > MAX_BYTES:
        raise DocumentError("Each document must be at most 5 MiB.")
    suffix = Path(name or "").suffix.lower()
    try:
        if suffix == ".txt":
            result = Document(raw.decode("utf-8-sig"), "txt")
        elif suffix == ".pdf":
            result = _pdf(raw)
        elif suffix == ".docx":
            result = _docx(raw)
        else:
            raise DocumentError("Use TXT, DOCX or a PDF with selectable text.")
    except DocumentError:
        raise
    except UnicodeDecodeError:
        raise DocumentError("Could not read the text. Save it as UTF-8 TXT.") from None
    except Exception:
        raise DocumentError("Could not read this file. Check the format or export a fresh copy.") from None
    if len(result.text) > MAX_CHARS:
        raise DocumentError("Use an excerpt with at most 120,000 characters.")
    return result
