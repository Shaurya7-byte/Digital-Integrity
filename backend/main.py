from text_routes import router as text_router
from review_routes import router as review_router
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel  # pyright: ignore[reportMissingImports]
from urllib.parse import urlparse
import tldextract
from services.url_features import EXTRACTOR, extract_url_features
from services.domain_analysis import analyze_domain
from services.final_prediction_service import (
    analyze_phishing_url,
    validate_url as validate_final_url
)
from services.image_similarity import MAX_FILE_BYTES, compare_images
app = FastAPI(
    title="EDI Project API",
    description="Digital Fraud, Copyright and Plagiarism Detection System"
)

app.include_router(text_router)
app.include_router(review_router)


class URLRequest(BaseModel):
    url: str

@app.get("/")
def home():
    return {
        "message": "EDI Project Backend Running"
    }

@app.get("/health")
def health():
    return {
        "status": "working"
    }

@app.get("/hello")
def say_hello():
    return {
        "message": "hello! welcome to EDI Project"
    }
@app.post("/api/v1/phishing/analyze")
def analyze_phishing(data: URLRequest):

    try:
        url = validate_final_url(data.url)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    try:
        return analyze_phishing_url(url)

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Phishing analysis could not be completed."
        ) from error

@app.post("/api/v1/images/compare")
def compare_image_files(
    original: UploadFile = File(...),
    comparison: UploadFile = File(...)
):

    # One extra byte is enough to detect a file over the limit.
    # The app keeps no archive. The upload framework may use a temporary file.
    contents = [
        upload.file.read(MAX_FILE_BYTES + 1)
        for upload in (original, comparison)
    ]

    try:
        return compare_images(*contents)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Image comparison could not be completed."
        ) from error

def parse_url(url):
    parsed = urlparse(url)

    return {
        "scheme": parsed.scheme,
        "hostname": parsed.hostname,
        "path": parsed.path,
        "query": parsed.query
    }

def extract_domain(url):
    extracted = EXTRACTOR(url)

    return {
        "subdomain": extracted.subdomain,
        "domain": extracted.domain,
        "suffix": extracted.suffix,
        "registered_domain": extracted.top_domain_under_public_suffix
    }

def validate_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in ["http", "https"]:
            return False
        if not parsed.hostname:
            return False
        
        return True
    except ValueError:
        return False