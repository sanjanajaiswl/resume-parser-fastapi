"""
Resume Parser API — FastAPI + OCR
Supports PDF (text & scanned), DOCX, and image uploads.
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
import uvicorn
import mimetypes

from parser import parse_resume
from models import ResumeResponse

app = FastAPI(
    title="Resume Parser API",
    description="Extract structured data from resumes using OCR and NLP.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/jpeg",
    "image/png",
    "image/tiff",
    "image/webp",
}

MAX_SIZE_MB = 10


@app.get("/", response_class=HTMLResponse, tags=["UI"])
def root():
    index_path = Path(__file__).resolve().parent / "index.html"
    return FileResponse(str(index_path))


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}


@app.post("/parse", response_model=ResumeResponse, tags=["Resume"])
async def parse(file: UploadFile = File(...)):
    """
    Upload a resume (PDF / DOCX / image) and receive structured JSON back.

    Supported formats:
    - **PDF** — text-based and scanned (OCR fallback)
    - **DOCX** — Microsoft Word
    - **Images** — JPEG, PNG, TIFF, WEBP
    """
    # Resolve MIME type if generic or missing
    content_type = file.content_type
    if content_type == "application/octet-stream" or not content_type:
        guessed_type, _ = mimetypes.guess_type(file.filename or "")
        if guessed_type:
            content_type = guessed_type

    # Validate MIME type
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type: {content_type}. "
                   f"Allowed: PDF, DOCX, JPEG, PNG, TIFF, WEBP",
        )

    # Read and size-check
    data = await file.read()
    size_mb = len(data) / (1024 * 1024)
    if size_mb > MAX_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Max {MAX_SIZE_MB} MB.",
        )

    try:
        result = parse_resume(data, file.filename, content_type)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Parsing failed: {exc}")

    return JSONResponse(content=result)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
