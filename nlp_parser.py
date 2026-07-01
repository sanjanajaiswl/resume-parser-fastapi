"""
NLP parsing layer.

Extracts: name, email, phone, location, LinkedIn, GitHub, summary,
          skills, education, experience, languages, certifications.

Approach:
  - regex for well-structured fields (email, phone, URLs)
  - section-header detection for blocks (skills, education, experience, …)
  - heuristics for name (first non-empty line before any contact info)
"""

from __future__ import annotations

import re
from typing import Optional


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}", re.I)
_PHONE_RE = re.compile(
    r"\b\d{10}\b"                             # 10-digit (Indian mobile)
    r"|(?:\+?\d{1,3}[\s\-.])?(?:\(?\d{2,4}\)?[\s\-.]){1,3}\d{3,4}",  # intl
    re.I,
)
_LINKEDIN_RE = re.compile(r"linkedin\.com/in/[\w\-]+", re.I)
_GITHUB_RE = re.compile(r"github\.com/[\w\-]+", re.I)
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.I)

# Section header keywords (lower-cased)
_SECTION_HEADERS: dict[str, list[str]] = {
    "summary":        ["summary", "profile", "about me", "objective", "professional summary"],
    "skills":         ["skills", "technical skills", "core competencies", "technologies", "tools"],
    "experience":     ["experience", "work experience", "employment", "professional experience", "work history"],
    "education":      ["education", "academic background", "qualifications", "academic qualifications"],
    "certifications": ["certifications", "certificates", "licenses", "accreditations"],
    "languages":      ["languages", "spoken languages"],
    "projects":       ["projects", "personal projects", "side projects"],
    "achievements":   ["achievements", "achievements & activities", "activities", "honors", "awards"],
}

# Degree keywords
_DEGREE_RE = re.compile(
    r"\b(b\.?sc?|b\.?e\.?|b\.?tech|b\.?a\.?|m\.?sc?|m\.?e\.?|m\.?tech|m\.?b\.?a|"
    r"ph\.?d|bachelor|master|associate|diploma|hnd|bca|mca|b\.?com|m\.?com)\b",
    re.I,
)

# Year
_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")

# Common skill tokens
_SKILL_SEPARATORS = re.compile(r"[,•|·/\n\t]+")


# ---------------------------------------------------------------------------
# Section splitter
# ---------------------------------------------------------------------------

def _split_sections(text: str) -> dict[str, str]:
    """Split resume text into named sections."""
    lines = text.splitlines()
    sections: dict[str, list[str]] = {"__header__": []}
    current = "__header__"

    for line in lines:
        stripped = line.strip()
        lower = stripped.lower()

        matched_section = None
        for section, keywords in _SECTION_HEADERS.items():
            # A line is a header if it *is* (or closely starts with) a keyword
            # and is short (headers are rarely > 50 chars)
            if len(stripped) < 60:
                for kw in keywords:
                    if lower == kw or lower.startswith(kw + ":") or lower.startswith(kw + " "):
                        matched_section = section
                        break
            if matched_section:
                break

        if matched_section:
            current = matched_section
            if current not in sections:
                sections[current] = []
        else:
            sections.setdefault(current, []).append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items()}


# ---------------------------------------------------------------------------
# Field extractors
# ---------------------------------------------------------------------------

def _extract_email(text: str) -> Optional[str]:
    m = _EMAIL_RE.search(text)
    return m.group(0).lower() if m else None


def _extract_phone(text: str) -> Optional[str]:
    m = _PHONE_RE.search(text)
    if m:
        raw = m.group(0).strip()
        # Basic sanity: must have ≥ 7 digits
        if len(re.sub(r"\D", "", raw)) >= 7:
            return raw
    return None


def _extract_linkedin(text: str) -> Optional[str]:
    m = _LINKEDIN_RE.search(text)
    return ("https://" + m.group(0)) if m else None


def _extract_github(text: str) -> Optional[str]:
    m = _GITHUB_RE.search(text)
    return ("https://" + m.group(0)) if m else None


def _extract_name(header_text: str) -> Optional[str]:
    """
    Heuristic: the name is usually the first non-empty line in the header
    that doesn't look like a URL, email, phone, or section keyword.
    """
    for line in header_text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        if _EMAIL_RE.search(clean):
            continue
        if _PHONE_RE.search(clean):
            continue
        if _URL_RE.search(clean):
            continue
        if len(clean.split()) > 6:
            continue  # too long to be a name
        if len(clean) < 2:
            continue
        # Likely a name: title-case words
        return clean
    return None


def _extract_location(header_text: str) -> Optional[str]:
    """Look for city/country patterns in the header block."""
    for line in header_text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        # Avoid lines that are clearly something else
        if _EMAIL_RE.search(clean) or _PHONE_RE.search(clean):
            continue
        # Simple heuristic: contains a comma and is short
        if "," in clean and len(clean) < 60:
            # Filter out LinkedIn-style entries
            if "linkedin" not in clean.lower() and "github" not in clean.lower():
                return clean
    return None


def _extract_skills(section_text: str) -> list[str]:
    if not section_text:
        return []
    skills = []
    for line in section_text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Strip sub-category label (e.g. "Programming Languages: Python, C")
        if ":" in line:
            line = line.split(":", 1)[1]
        tokens = _SKILL_SEPARATORS.split(line)
        for t in tokens:
            t = t.strip(" -–—•·")
            if 1 < len(t) < 60 and not t.lower().startswith("skill"):
                skills.append(t)
    return [s for s in skills if s]


def _extract_education(section_text: str) -> list[dict]:
    if not section_text:
        return []
    entries = []
    blocks = re.split(r"\n{2,}", section_text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        year_matches = _YEAR_RE.findall(block)
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if not lines:
            continue

        # "Degree | Institution" pattern on a single line
        degree, institution = None, None
        first = lines[0]
        pipe_parts = [p.strip() for p in first.split("|")]
        if len(pipe_parts) >= 2:
            degree = pipe_parts[0]
            institution = pipe_parts[1]
        else:
            degree_match = _DEGREE_RE.search(first)
            if degree_match:
                degree = first
                institution = lines[1] if len(lines) > 1 else None
            else:
                institution = first
                degree = lines[1] if len(lines) > 1 else None

        # Year range "2023 – 2027" → keep both
        year = None
        if len(year_matches) >= 2:
            year = f"{year_matches[0]} – {year_matches[-1]}"
        elif len(year_matches) == 1:
            year = year_matches[0]

        entries.append({"degree": degree, "institution": institution, "year": year})
    return entries


def _extract_experience(section_text: str) -> list[dict]:
    if not section_text:
        return []
    entries = []
    blocks = re.split(r"\n{2,}", section_text)
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if not lines:
            continue
        year_matches = _YEAR_RE.findall(block)
        title, company = None, None
        first = lines[0]
        at_split = re.split(r"\s+(?:at|@)\s+", first, maxsplit=1, flags=re.I)
        if len(at_split) == 2:
            title, company = at_split[0].strip(), at_split[1].strip()
        else:
            title = first
            company = lines[1] if len(lines) > 1 else None

        duration = None
        if len(year_matches) >= 2:
            duration = f"{year_matches[0]} – {year_matches[-1]}"
        elif len(year_matches) == 1:
            duration = year_matches[0]

        description = "\n".join(lines[2:]) if len(lines) > 2 else None
        entries.append({"title": title, "company": company, "duration": duration, "description": description})
    return entries


def _extract_certifications(section_text: str) -> list[str]:
    if not section_text:
        return []
    certs = []
    for line in section_text.splitlines():
        line = line.strip(" -–•·")
        if line:
            certs.append(line)
    return certs


def _extract_languages(section_text: str) -> list[str]:
    if not section_text:
        return []
    tokens = _SKILL_SEPARATORS.split(section_text)
    return [t.strip() for t in tokens if t.strip()]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_fields(raw_text: str) -> dict:
    sections = _split_sections(raw_text)
    header = sections.get("__header__", raw_text[:500])

    # Strip "ACHIEVEMENTS & ACTIVITIES" header that bled into certifications
    certs_raw = sections.get("certifications", "")
    certs_lines = [
        l for l in certs_raw.splitlines()
        if l.strip() and "achievements" not in l.lower()
    ]
    certs_clean = "\n".join(certs_lines)

    return {
        "name":           _extract_name(header),
        "email":          _extract_email(raw_text),
        "phone":          _extract_phone(raw_text),
        "location":       _extract_location(header),
        "linkedin":       _extract_linkedin(raw_text),
        "github":         _extract_github(raw_text),
        "summary":        sections.get("summary") or None,
        "skills":         _extract_skills(sections.get("skills", "")),
        "education":      _extract_education(sections.get("education", "")),
        "experience":     _extract_experience(sections.get("experience", "")),
        "projects":       _extract_certifications(sections.get("projects", "")),
        "certifications": _extract_certifications(certs_clean),
        "achievements":   _extract_certifications(sections.get("achievements", "")),
        "languages":      _extract_languages(sections.get("languages", "")),
    }
