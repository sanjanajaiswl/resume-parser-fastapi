# Resume Parser API

A FastAPI service that extracts structured data from resumes using OCR and NLP.

## Features

| Capability | Detail |
|---|---|
| **File types** | PDF (text & scanned), DOCX, JPEG, PNG, TIFF, WEBP |
| **OCR** | Tesseract — auto-triggered for scanned/image PDFs |
| **Fields extracted** | Name, email, phone, location, LinkedIn, GitHub, summary, skills, education, experience, certifications, languages |
| **Confidence score** | 0–1 based on filled top-level fields |
| **Max file size** | 10 MB |

## Architecture

```
POST /parse (file upload)
        │
        ▼
   extractor.py          ← picks strategy by MIME type
   ┌──────────────────────────────────────────────┐
   │  PDF  →  pdfplumber (text layer)             │
   │           └─ sparse text? → Tesseract OCR    │
   │  DOCX →  python-docx                         │
   │  Image → Tesseract OCR                       │
   └──────────────────────────────────────────────┘
        │
        ▼  raw text
   nlp_parser.py         ← regex + section-header heuristics
        │
        ▼  structured dict
   models.py (Pydantic)  ← validated JSON response
```

## Quick Start

### Local (bare-metal)

```bash
# 1. Install Tesseract (system package)
#    macOS:   brew install tesseract
#    Ubuntu:  sudo apt install tesseract-ocr

# 2. Install Python deps
pip install -r requirements.txt

# 3. Run the API
uvicorn app.main:app --reload --port 8000
```

Open the interactive docs: http://localhost:8000/docs

### Docker

```bash
docker build -t resume-parser .
docker run -p 8000:8000 resume-parser
```

## API Reference

### `POST /parse`

Upload a resume file and receive structured JSON.

**Request** — `multipart/form-data`

| Field | Type | Description |
|---|---|---|
| `file` | File | Resume file (PDF / DOCX / image) |

**Response**

```json
{
  "name": "Jane Smith",
  "email": "jane@example.com",
  "phone": "+1 (555) 987-6543",
  "location": "San Francisco, CA",
  "linkedin": "https://linkedin.com/in/janesmith",
  "github": "https://github.com/janesmith",
  "summary": "Full-stack engineer with 8 years experience...",
  "skills": ["Python", "React", "PostgreSQL", "Docker"],
  "education": [
    {
      "degree": "B.Sc Computer Science",
      "institution": "Stanford University",
      "year": "2016"
    }
  ],
  "experience": [
    {
      "title": "Senior Engineer",
      "company": "Stripe",
      "duration": "2019 – 2024",
      "description": "Built payment infrastructure..."
    }
  ],
  "certifications": ["AWS Solutions Architect"],
  "languages": ["English", "French"],
  "raw_text": "Jane Smith\njane@example.com...",
  "ocr_used": false,
  "confidence": 0.83
}
```

**curl example**

```bash
curl -X POST http://localhost:8000/parse \
  -F "file=@resume.pdf"
```

**Python example**

```python
import httpx

with open("resume.pdf", "rb") as f:
    r = httpx.post(
        "http://localhost:8000/parse",
        files={"file": ("resume.pdf", f, "application/pdf")},
    )
print(r.json())
```

### `GET /health`

Returns `{"status": "healthy"}`.

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## Extending the Parser

### Add a new field (e.g. Twitter handle)

1. Add a `twitter` field to `app/models.py`
2. Add a regex extractor in `app/nlp_parser.py`
3. Call it inside `parse_fields()` and include the result

### Swap in a different OCR engine

Replace the `_ocr_pdf` / `extract_image` functions in `app/extractor.py`.
The rest of the stack is unchanged.

### Use spaCy NER for better name extraction

```bash
pip install spacy
python -m spacy download en_core_web_sm
```

Then in `nlp_parser.py`:

```python
import spacy
nlp = spacy.load("en_core_web_sm")

def _extract_name_ner(text: str):
    doc = nlp(text[:500])
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text
    return None
```

## Limitations & Notes

- **Name extraction** uses a first-line heuristic; unusual resume layouts may mis-identify it.
- **Year parsing** in education/experience blocks captures the most recent year; ranges like "2019–2022" require two year tokens on the same block.
- **OCR accuracy** depends on scan quality and Tesseract's language models. For non-English resumes, install the relevant Tesseract language pack (`tesseract-ocr-<lang>`).
