"""
FastAPI service for the Resume Intelligence workspace.

The API exposes resume parsing, resume-to-job matching, skill taxonomy lookup,
and a production-style single page interface served from /.
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parser import ResumeParser, SKILLS_DB

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx"}

app = FastAPI(
    title="Resume Intelligence API",
    version="2.0.0",
    description="Resume parsing, skill extraction, and job-fit analysis.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

resume_parser = ResumeParser()


class TextRequest(BaseModel):
    text: str = Field(..., min_length=1)
    job_description: str | None = None


class MatchRequest(BaseModel):
    resume_text: str = Field(..., min_length=1)
    job_description: str = Field(..., min_length=1)


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_pdf(content: bytes) -> str:
    try:
        import fitz
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="PDF parsing is not installed. Run: pip install PyMuPDF",
        ) from exc

    try:
        document = fitz.open(stream=content, filetype="pdf")
        return "\n".join(page.get_text("text") for page in document)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not read this PDF file.") from exc


def extract_text_from_docx(content: bytes) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="DOCX parsing is not installed. Run: pip install python-docx",
        ) from exc

    try:
        document = Document(io.BytesIO(content))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Could not read this DOCX file.") from exc


def extract_text_from_upload(file_name: str, content: bytes) -> str:
    extension = Path(file_name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Upload a resume as PDF, DOCX, or TXT.",
        )

    if extension == ".pdf":
        return normalize_text(extract_text_from_pdf(content))
    if extension == ".docx":
        return normalize_text(extract_text_from_docx(content))

    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return normalize_text(content.decode(encoding))
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="Could not decode this text file.")


def skill_categories(skills: list[str]) -> dict[str, list[str]]:
    skill_set = {skill.lower() for skill in skills}
    grouped: dict[str, list[str]] = {}
    for category, known_skills in SKILLS_DB.items():
        matches = sorted(skill for skill in known_skills if skill.lower() in skill_set)
        if matches:
            grouped[category] = matches
    return grouped


def tokenize_keywords(text: str) -> set[str]:
    stopwords = {
        "and", "the", "for", "with", "from", "that", "this", "you", "your", "are",
        "will", "have", "has", "our", "their", "into", "using", "work", "team",
        "experience", "role", "skills", "years", "ability", "strong", "build",
    }
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9+#.-]{2,}", text.lower())
    return {word for word in words if word not in stopwords}


def job_match(parsed: dict[str, Any], job_description: str | None) -> dict[str, Any] | None:
    if not job_description or not job_description.strip():
        return None

    resume_skills = {skill.lower() for skill in parsed["skills"]}
    jd_words = tokenize_keywords(job_description)
    skill_universe = {skill.lower() for skills in SKILLS_DB.values() for skill in skills}
    required_skills = sorted(jd_words.intersection(skill_universe))
    matched_skills = sorted(resume_skills.intersection(required_skills))
    missing_skills = sorted(set(required_skills) - set(matched_skills))

    keyword_overlap = tokenize_keywords(parsed["raw_text"]).intersection(jd_words)
    skill_score = 100 if not required_skills else round(len(matched_skills) / len(required_skills) * 100)
    keyword_score = min(100, round(len(keyword_overlap) / max(len(jd_words), 1) * 100))
    overall_score = round((skill_score * 0.75) + (keyword_score * 0.25))

    return {
        "overall_score": overall_score,
        "skill_score": skill_score,
        "keyword_score": keyword_score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "matched_keywords": sorted(keyword_overlap)[:30],
    }


def profile_strength(parsed: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "contact": bool(parsed.get("email") and parsed.get("phone")),
        "location": bool(parsed.get("location")),
        "skills": len(parsed.get("skills", [])) >= 5,
        "education": bool(parsed.get("education")),
        "experience": bool(parsed.get("experience")),
    }
    score = round(sum(checks.values()) / len(checks) * 100)
    return {"score": score, "checks": checks}


def clean_education_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    valid_institution = re.compile(
        r"\b(University|College|Institute|School|Academy|Polytechnic)\b"
    )
    valid_degree = re.compile(
        r"^(Ph\.D\.?|Doctor|M\.S\.|M\.Sc\.|Master|B\.S\.|B\.Tech\.?|B\.E\.|Bachelor|Associate)(?=\s|$)"
    )
    cleaned = []
    seen = set()
    for item in items or []:
        degree = str(item.get("degree") or "").strip()
        institution = str(item.get("institution") or "").strip()
        if not valid_degree.search(degree) or not valid_institution.search(institution):
            continue
        key = (degree.lower(), institution.lower())
        if key in seen:
            continue
        seen.add(key)
        cleaned.append({
            "degree": degree,
            "institution": institution,
            "year": item.get("year"),
            "gpa": item.get("gpa"),
        })
    return cleaned


def enrich_result(parsed: dict[str, Any], job_description: str | None = None) -> dict[str, Any]:
    education = clean_education_items(parsed.get("education", []))
    parsed = {**parsed, "education": education}
    return {
        "candidate": {
            "name": parsed.get("name"),
            "email": parsed.get("email"),
            "phone": parsed.get("phone"),
            "location": parsed.get("location"),
        },
        "skills": parsed.get("skills", []),
        "skill_categories": skill_categories(parsed.get("skills", [])),
        "education": education,
        "experience": parsed.get("experience", []),
        "profile_strength": profile_strength(parsed),
        "job_match": job_match(parsed, job_description),
        "raw_text": parsed.get("raw_text", ""),
    }


@app.get("/")
async def index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        return {"status": "ok", "message": "Resume Intelligence API is running."}
    return FileResponse(index_file)


@app.post("/parse/text")
async def parse_text(req: TextRequest):
    text = normalize_text(req.text)
    if not text:
        raise HTTPException(status_code=400, detail="Paste resume text before parsing.")
    parsed = resume_parser.parse_text(text).to_dict()
    return enrich_result(parsed, req.job_description)


@app.post("/parse/file")
async def parse_file(
    file: UploadFile = File(...),
    job_description: str | None = Form(default=None),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File size must be under 8 MB.")

    text = extract_text_from_upload(file.filename or "resume", content)
    if not text:
        raise HTTPException(status_code=400, detail="No readable resume text was found.")

    parsed = resume_parser.parse_text(text).to_dict()
    return enrich_result(parsed, job_description)


@app.post("/match")
async def match_resume(req: MatchRequest):
    parsed = resume_parser.parse_text(normalize_text(req.resume_text)).to_dict()
    return enrich_result(parsed, req.job_description)


@app.get("/skills/categories")
async def get_skill_categories():
    return {"categories": {key: sorted(value) for key, value in SKILLS_DB.items()}}


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "Resume Intelligence API",
        "supported_uploads": sorted(SUPPORTED_EXTENSIONS),
    }
