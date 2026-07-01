"""Orchestrator: extract text → parse fields → extract hyperlinks → return dict."""

from __future__ import annotations

from extractor import extract_text
from nlp_parser import parse_fields
from hyperlink_extractor import extract_hyperlinks


def parse_resume(data: bytes, filename: str, content_type: str) -> dict:
    raw_text, ocr_used = extract_text(data, content_type)
    fields = parse_fields(raw_text)

    # Extract all hyperlinks (annotation layer + regex)
    hyperlinks = extract_hyperlinks(data, raw_text, content_type)
    fields["hyperlinks"] = hyperlinks

    fields["raw_text"] = raw_text
    fields["ocr_used"] = ocr_used

    # Simple confidence score: ratio of non-None top-level fields
    top_fields = ["name", "email", "phone", "skills", "education", "experience"]
    filled = sum(1 for f in top_fields if fields.get(f))
    fields["confidence"] = round(filled / len(top_fields), 2)
    return fields
