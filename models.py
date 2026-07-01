"""Pydantic models for request/response validation."""

from typing import Optional
from pydantic import BaseModel, EmailStr


class Education(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None


class Experience(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    duration: Optional[str] = None
    description: Optional[str] = None


class Hyperlink(BaseModel):
    url: str
    text: Optional[str] = None
    source: str          # "annotation" | "regex"
    type: str            # "linkedin" | "github" | "twitter" | "portfolio" | "other" …


class ResumeResponse(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    summary: Optional[str] = None
    skills: list[str] = []
    education: list[Education] = []
    experience: list[Experience] = []
    projects: list[str] = []
    languages: list[str] = []
    certifications: list[str] = []
    achievements: list[str] = []
    hyperlinks: list[Hyperlink] = []
    raw_text: Optional[str] = None
    ocr_used: bool = False
    confidence: Optional[float] = None
