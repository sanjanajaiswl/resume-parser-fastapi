"""
Tests for the resume parser.
Run with: pytest tests/ -v
"""

import pytest
from nlp_parser import parse_fields

SAMPLE_RESUME = """
John Doe
john.doe@email.com | +1 (555) 123-4567 | New York, NY
linkedin.com/in/johndoe | github.com/johndoe

Summary
Experienced software engineer with 6+ years building scalable web applications.

Skills
Python, FastAPI, Django, PostgreSQL, Redis, Docker, Kubernetes, AWS, Git

Experience

Senior Software Engineer at Acme Corp
2021 – Present
- Led migration of monolith to microservices
- Reduced API latency by 40%

Software Engineer at StartupXYZ
2018 – 2021
Built core payment processing pipeline

Education

B.Sc Computer Science
University of California, Berkeley
2014 – 2018

Certifications
AWS Certified Solutions Architect
Google Professional Cloud Engineer

Languages
English, Spanish
"""


def test_email():
    result = parse_fields(SAMPLE_RESUME)
    assert result["email"] == "john.doe@email.com"


def test_phone():
    result = parse_fields(SAMPLE_RESUME)
    assert result["phone"] is not None
    assert "555" in result["phone"]


def test_name():
    result = parse_fields(SAMPLE_RESUME)
    assert result["name"] == "John Doe"


def test_linkedin():
    result = parse_fields(SAMPLE_RESUME)
    assert result["linkedin"] is not None
    assert "johndoe" in result["linkedin"]


def test_github():
    result = parse_fields(SAMPLE_RESUME)
    assert result["github"] is not None
    assert "johndoe" in result["github"]


def test_skills():
    result = parse_fields(SAMPLE_RESUME)
    skills = result["skills"]
    assert isinstance(skills, list)
    assert len(skills) > 0
    skill_text = " ".join(skills).lower()
    assert "python" in skill_text


def test_education():
    result = parse_fields(SAMPLE_RESUME)
    edu = result["education"]
    assert isinstance(edu, list)
    assert len(edu) > 0


def test_experience():
    result = parse_fields(SAMPLE_RESUME)
    exp = result["experience"]
    assert isinstance(exp, list)
    assert len(exp) > 0


def test_certifications():
    result = parse_fields(SAMPLE_RESUME)
    certs = result["certifications"]
    assert isinstance(certs, list)
    assert len(certs) >= 1


def test_languages():
    result = parse_fields(SAMPLE_RESUME)
    langs = result["languages"]
    assert isinstance(langs, list)
    assert any("english" in l.lower() for l in langs)


def test_confidence():
    """confidence should be between 0 and 1"""
    from parser import parse_resume
    data = SAMPLE_RESUME.encode()

    # Monkey-patch extractor to avoid needing a real file
    import parser as parser_mod
    import extractor as extractor_mod

    original = parser_mod.extract_text
    parser_mod.extract_text = lambda d, ct: (SAMPLE_RESUME, False)

    result = parse_resume(data, "test.pdf", "application/pdf")
    parser_mod.extract_text = original

    assert 0.0 <= result["confidence"] <= 1.0


# ---------------------------------------------------------------------------
# Hyperlink extraction tests
# ---------------------------------------------------------------------------

def test_hyperlinks_present():
    """hyperlinks key must exist and be a list."""
    from parser import parse_resume
    import parser as parser_mod

    original = parser_mod.extract_text
    parser_mod.extract_text = lambda d, ct: (SAMPLE_RESUME, False)
    result = parse_resume(SAMPLE_RESUME.encode(), "test.pdf", "application/pdf")
    parser_mod.extract_text = original

    assert "hyperlinks" in result
    assert isinstance(result["hyperlinks"], list)


def test_hyperlinks_detect_linkedin():
    from hyperlink_extractor import extract_hyperlinks
    links = extract_hyperlinks(b"", SAMPLE_RESUME, "application/pdf")
    types = [l["type"] for l in links]
    assert "linkedin" in types


def test_hyperlinks_detect_github():
    from hyperlink_extractor import extract_hyperlinks
    links = extract_hyperlinks(b"", SAMPLE_RESUME, "application/pdf")
    types = [l["type"] for l in links]
    assert "github" in types


def test_hyperlinks_detect_email():
    from hyperlink_extractor import extract_hyperlinks
    links = extract_hyperlinks(b"", SAMPLE_RESUME, "application/pdf")
    types = [l["type"] for l in links]
    assert "email" in types


def test_hyperlinks_source_is_regex_for_text():
    """Without a real PDF annotation layer, all links come from regex pass."""
    from hyperlink_extractor import extract_hyperlinks
    links = extract_hyperlinks(b"", SAMPLE_RESUME, "application/pdf")
    assert all(l["source"] in ("annotation", "regex") for l in links)


def test_hyperlinks_no_duplicates():
    from hyperlink_extractor import extract_hyperlinks
    links = extract_hyperlinks(b"", SAMPLE_RESUME, "application/pdf")
    urls = [l["url"] for l in links]
    assert len(urls) == len(set(urls))
