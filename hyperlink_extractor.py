"""
Hyperlink extraction layer.

Two-pass strategy:
  1. Annotation layer  — for PDFs, read embedded hyperlink annotations via PyMuPDF.
     These are the actual clickable links the author added (LinkedIn, GitHub, portfolio, etc.)
  2. Regex fallback    — scan raw text for URL patterns not captured by annotations
     (useful for DOCX / images where there is no annotation layer, or for bare URLs
     typed inline in PDFs).

Each hyperlink is classified into one of:
    linkedin | github | twitter | portfolio | email | other
"""

from __future__ import annotations

import re
from typing import Optional


# ---------------------------------------------------------------------------
# URL regex (text-based pass)
# ---------------------------------------------------------------------------

_URL_RE = re.compile(
    r"(?:https?://|www\.)[a-zA-Z0-9\-]+(?:\.[a-zA-Z0-9\-]+)*(?:/[^\s,;\"'<>)\]]*)?"
    r"|(?:linkedin\.com|github\.com|twitter\.com|x\.com)(?:/[^\s,;\"'<>)\]]*)?",
    re.I,
)

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}", re.I)


# ---------------------------------------------------------------------------
# URL classifier
# ---------------------------------------------------------------------------

def _classify_url(url: str) -> str:
    u = url.lower()
    if "linkedin.com" in u:
        return "linkedin"
    if "github.com" in u:
        return "github"
    if "twitter.com" in u or "x.com" in u:
        return "twitter"
    if "gitlab.com" in u or "bitbucket.org" in u:
        return "repository"
    if "kaggle.com" in u:
        return "kaggle"
    if "stackoverflow.com" in u:
        return "stackoverflow"
    if "medium.com" in u or "dev.to" in u or "hashnode" in u or "substack" in u:
        return "blog"
    if "behance.net" in u or "dribbble.com" in u or "figma.com" in u:
        return "design_portfolio"
    if "leetcode.com" in u or "hackerrank.com" in u or "codechef.com" in u:
        return "coding_profile"
    # Anything with a personal-looking path is a portfolio
    if re.search(r"portfolio|projects|work|about", u):
        return "portfolio"
    return "other"


def _normalise_url(url: str) -> str:
    """Ensure URL has a scheme."""
    if not re.match(r"^https?://", url, re.I):
        return "https://" + url
    return url


# ---------------------------------------------------------------------------
# Pass 1: PDF annotation layer (PyMuPDF)
# ---------------------------------------------------------------------------

def _extract_pdf_annotations(data: bytes) -> list[dict]:
    """Return hyperlinks from PDF annotation layer via PyMuPDF."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return []

    results: list[dict] = []
    seen: set[str] = set()

    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:
        return []

    for page in doc:
        for link in page.get_links():
            uri = link.get("uri", "")
            if not uri:
                continue
            uri = uri.strip()
            if uri in seen:
                continue
            seen.add(uri)

            # Try to grab the display text from the rect area
            rect = link.get("from")
            display_text: Optional[str] = None
            if rect:
                try:
                    display_text = page.get_textbox(rect).strip() or None
                except Exception:
                    pass

            results.append({
                "url":    _normalise_url(uri),
                "text":   display_text,
                "source": "annotation",
                "type":   _classify_url(uri),
            })

    return results


# ---------------------------------------------------------------------------
# Pass 2: Regex scan of raw text
# ---------------------------------------------------------------------------

def _extract_regex_links(raw_text: str, already_seen: set[str]) -> list[dict]:
    """Regex scan for URLs and email addresses not already captured."""
    results: list[dict] = []

    # Plain URLs
    for m in _URL_RE.finditer(raw_text):
        url = _normalise_url(m.group(0).rstrip(".,;)>"))
        if url in already_seen:
            continue
        already_seen.add(url)
        results.append({
            "url":    url,
            "text":   None,
            "source": "regex",
            "type":   _classify_url(url),
        })

    # Email addresses (treat as a link type)
    for m in _EMAIL_RE.finditer(raw_text):
        mailto = "mailto:" + m.group(0).lower()
        if mailto in already_seen:
            continue
        already_seen.add(mailto)
        results.append({
            "url":    mailto,
            "text":   m.group(0),
            "source": "regex",
            "type":   "email",
        })

    return results


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_hyperlinks(data: bytes, raw_text: str, content_type: str) -> list[dict]:
    """
    Extract all hyperlinks from a resume.

    Returns a list of dicts:
        {url, text, source ("annotation"|"regex"), type}
    """
    results: list[dict] = []
    seen_urls: set[str] = set()

    # Pass 1 — annotation layer (PDF only)
    if content_type == "application/pdf":
        annotations = _extract_pdf_annotations(data)
        for link in annotations:
            seen_urls.add(link["url"])
        results.extend(annotations)

    # Pass 2 — regex over raw text
    regex_links = _extract_regex_links(raw_text, seen_urls)
    results.extend(regex_links)

    return results
