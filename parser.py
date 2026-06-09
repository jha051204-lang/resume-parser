"""
Resume Parsing System — NLP-based structured data extraction
Uses spaCy NER + custom rules to extract skills, education, experience
Author: Sumit Jha
"""

import re
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
import json

try:
    import spacy
except ImportError:
    spacy = None

if spacy:
    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError:
        nlp = None
else:
    nlp = None


# ── Data Models ─────────────────────────────────────────────────────────────

@dataclass
class Education:
    degree: str
    institution: str
    year: Optional[str] = None
    gpa: Optional[str] = None


@dataclass
class Experience:
    title: str
    company: str
    duration: Optional[str] = None
    description: list[str] = field(default_factory=list)


@dataclass
class ParsedResume:
    name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    location: Optional[str]
    skills: list[str]
    education: list[Education]
    experience: list[Experience]
    raw_text: str

    def to_dict(self):
        return asdict(self)

    def to_json(self, indent=2):
        return json.dumps(self.to_dict(), indent=indent)


# ── Skills Database ──────────────────────────────────────────────────────────

SKILLS_DB = {
    "languages": ["python", "sql", "javascript", "java", "r", "c++", "typescript", "go", "rust", "c#", "html", "css"],
    "ml_ai": ["tensorflow", "pytorch", "scikit-learn", "keras", "transformers", "llm", "nlp",
              "openai", "langchain", "faiss", "rag", "bert", "gpt", "huggingface", "mlflow",
              "xgboost", "lightgbm", "opencv", "llama", "ollama", "computer vision"],
    "data_engineering": ["spark", "pyspark", "airflow", "kafka", "snowflake", "dbt", "etl",
                         "hadoop", "databricks", "pandas", "numpy"],
    "backend": ["fastapi", "flask", "django", "rest api", "graphql", "node.js", "express", "spring boot"],
    "databases": ["mysql", "postgresql", "mongodb", "redis", "elasticsearch", "postgres",
                  "sqlite", "oracle", "dynamodb"],
    "cloud_devops": ["aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "github actions",
                     "terraform", "jenkins", "vercel", "netlify"],
    "visualization": ["power bi", "tableau", "matplotlib", "seaborn", "plotly", "looker"],
}

ALL_SKILLS = {skill for skills in SKILLS_DB.values() for skill in skills}


def get_entities(text: str, labels: tuple[str, ...]) -> list[str]:
    if not nlp:
        return []
    doc = nlp(text)
    return [ent.text for ent in doc.ents if ent.label_ in labels]


# ── Extractors ───────────────────────────────────────────────────────────────

def extract_email(text: str) -> Optional[str]:
    match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
    return match.group(0) if match else None


def extract_phone(text: str) -> Optional[str]:
    match = re.search(r"(\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}", text)
    return match.group(0).strip() if match else None


def extract_name(text: str) -> Optional[str]:
    """Extract name from first 3 lines using spaCy PERSON entity."""
    first_lines = "\n".join(text.strip().split("\n")[:3])
    people = get_entities(first_lines, ("PERSON",))
    if people:
        return people[0]
    # Fallback: first non-empty line that's not email/phone
    for line in text.strip().split("\n")[:3]:
        line = line.strip()
        if line and not re.search(r"[@\d\|•]", line) and len(line) < 50:
            return line
    return None


def extract_location(text: str) -> Optional[str]:
    """Extract city/state using spaCy GPE entities."""
    locations = get_entities(text[:500], ("GPE",))
    if locations:
        return locations[0]

    location_match = re.search(
        r"\b([A-Z][a-zA-Z .'-]+,\s*(?:[A-Z]{2}|[A-Z][a-zA-Z .'-]+))\b",
        text[:500],
    )
    if location_match:
        return location_match.group(1).strip()
    return None


def extract_skills(text: str) -> list[str]:
    """Match skills from skills database against resume text."""
    text_lower = text.lower()
    found = []
    for skill in ALL_SKILLS:
        # Word boundary match
        pattern = r"\b" + re.escape(skill) + r"\b"
        if re.search(pattern, text_lower):
            found.append(skill)
    return sorted(set(found))


def extract_education_legacy_loose(text: str) -> list[Education]:
    """Extract education entries using pattern matching."""
    results = []
    degree_patterns = [
        r"Ph\.?D\.?(?:\s+in\s+[A-Za-z &]+)?|Doctor of [A-Za-z &]+",
        r"M\.?S\.?(?:\s+in\s+[A-Za-z &]+|\s+[A-Za-z &]+)?|M\.?Sc\.?(?:\s+[A-Za-z &]+)?|Master'?s? (?:of|in) [A-Za-z &]+",
        r"B\.?S\.?(?:\s+in\s+[A-Za-z &]+|\s+[A-Za-z &]+)?|B\.?Tech\.?(?:\s+[A-Za-z &]+)?|B\.?E\.?(?:\s+[A-Za-z &]+)?|Bachelor'?s? (?:of|in) [A-Za-z &]+",
        r"Associate'?s? (?:of|in) [A-Za-z &]+",
    ]
    degree_regex = re.compile("|".join(f"(?:{pattern})" for pattern in degree_patterns), re.IGNORECASE)
    year_pattern = r"(20\d{2}|19\d{2})"
    gpa_pattern = r"GPA[:\s]+([0-9]\.[0-9]{1,2})"

    lines = text.split("\n")
    for i, line in enumerate(lines):
        match = degree_regex.search(line)
        if not match:
            continue

        context_lines = [line]
        if i + 1 < len(lines):
            next_line = lines[i + 1].strip()
            if next_line and not degree_regex.search(next_line):
                context_lines.append(next_line)
        context = " ".join(context_lines)

        degree = match.group(0).strip(" -|,")
        after_degree = line[match.end():].strip(" -–—|,")

        year_match = re.search(year_pattern, context)
        gpa_match = re.search(gpa_pattern, context, re.IGNORECASE)
        institution_source = after_degree or context
        institution_source = re.sub(gpa_pattern, "", institution_source, flags=re.IGNORECASE)
        institution_source = re.sub(year_pattern, "", institution_source)
        institution_source = re.sub(r"\bGPA\b[:\s]*", "", institution_source, flags=re.IGNORECASE)
        institution_source = institution_source.strip(" -–—|,")

        organizations = get_entities(context, ("ORG", "FAC"))
        institution_match = re.search(
            r"([A-Z][A-Za-z .&'-]+(?:University|College|Institute|School)[A-Za-z .&'-,]*)",
            institution_source,
        )
        institution = (
            institution_match.group(1).strip(" -–—|,")
            if institution_match
            else organizations[0]
            if organizations
            else institution_source
            if institution_source
            else "Unknown Institution"
        )

        if institution_source and re.search(r"\b(University|College|Institute|School)\b", institution_source):
            institution = institution_source

        results.append(Education(
            degree=degree,
            institution=institution,
            year=year_match.group(0) if year_match else None,
            gpa=gpa_match.group(1) if gpa_match else None,
        ))
    return results


def extract_education_legacy_section(text: str) -> list[Education]:
    """Extract education entries from the education section only."""
    results = []
    degree_regex = re.compile(
        r"^\s*(?P<degree>"
        r"Ph\.D\.?(?:\s+(?:in|of)\s+[A-Za-z &]+)?|"
        r"Doctor of [A-Za-z &]+|"
        r"M\.S\.(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"MS(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"M\.Sc\.(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"Master'?s? (?:of|in) [A-Za-z &]+|"
        r"B\.S\.(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"BS(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"B\.Tech\.?(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"B\.E\.(?:\s+(?:in\s+)?[A-Za-z &]+)?|"
        r"Bachelor'?s? (?:of|in) [A-Za-z &]+|"
        r"Associate'?s? (?:of|in) [A-Za-z &]+"
        r")\b",
    )
    year_pattern = r"(20\d{2}|19\d{2})"
    gpa_pattern = r"GPA[:\s]+([0-9]\.[0-9]{1,2})"
    section_headers = {
        "summary", "profile", "objective", "experience", "work experience",
        "professional experience", "projects", "skills", "technical skills",
        "tools", "tools/frameworks", "frameworks", "certifications", "awards",
        "publications", "contact", "links", "achievements", "leadership",
        "languages", "research", "portfolio", "professional summary",
    }

    all_lines = [line.strip() for line in text.split("\n")]
    education_start = next(
        (idx for idx, line in enumerate(all_lines) if re.fullmatch(r"education\s*:?", line, re.IGNORECASE)),
        None,
    )

    if education_start is not None:
        candidate_lines = []
        for line in all_lines[education_start + 1:]:
            normalized = line.lower().rstrip(":")
            is_known_header = normalized in section_headers
            is_resume_header = (
                bool(line)
                and len(line) <= 40
                and re.fullmatch(r"[A-Z][A-Z0-9 /&+-]*:?", line) is not None
                and not degree_regex.search(line)
            )
            if is_known_header or is_resume_header:
                break
            if line:
                candidate_lines.append(line)
    else:
        return []

    for i, line in enumerate(candidate_lines):
        match = degree_regex.search(line)
        if not match:
            continue

        context_lines = [line]
        if i + 1 < len(candidate_lines):
            next_line = candidate_lines[i + 1].strip()
            if next_line and not degree_regex.search(next_line):
                context_lines.append(next_line)
        context = " ".join(context_lines)

        degree = match.group("degree").strip(" -|,")
        after_degree = line[match.end():].strip(" -–—|,")
        year_match = re.search(year_pattern, context)
        gpa_match = re.search(gpa_pattern, context, re.IGNORECASE)

        institution = after_degree or context
        institution = re.sub(gpa_pattern, "", institution, flags=re.IGNORECASE)
        institution = re.sub(year_pattern, "", institution)
        institution = re.sub(r"\bGPA\b[:\s]*", "", institution, flags=re.IGNORECASE)
        institution = institution.strip(" -–—|,") or "Unknown Institution"

        if not re.search(r"\b(University|College|Institute|School|Academy|Polytechnic)\b", institution):
            continue

        results.append(Education(
            degree=degree,
            institution=institution,
            year=year_match.group(0) if year_match else None,
            gpa=gpa_match.group(1) if gpa_match else None,
        ))

    return results


def extract_education(text: str) -> list[Education]:
    """Extract degree and institution pairs only from the EDUCATION section."""
    lines = [line.strip() for line in text.splitlines()]
    education_start = next(
        (idx for idx, line in enumerate(lines) if re.fullmatch(r"education\s*:?", line, re.IGNORECASE)),
        None,
    )
    if education_start is None:
        return []

    stop_headers = {
        "summary", "profile", "objective", "work experience", "experience",
        "professional experience", "technical skills", "skills", "projects",
        "certifications", "awards", "publications", "tools", "tools/frameworks",
        "languages", "leadership", "achievements", "research", "contact",
    }
    education_lines = []
    for line in lines[education_start + 1:]:
        if not line:
            continue

        normalized = line.lower().strip(":")
        header_like = (
            normalized in stop_headers
            or (
                len(line) <= 42
                and re.fullmatch(r"[A-Z][A-Z0-9 /&+-]*:?", line) is not None
            )
        )
        if header_like:
            break
        education_lines.append(line)

    degree_start = re.compile(
        r"^(?P<degree_prefix>"
        r"Ph\.D\.?|Doctor of|"
        r"M\.S\.|M\.Sc\.|Master(?:'s)?(?: of| in)?|"
        r"B\.S\.|B\.Tech\.?|B\.E\.|Bachelor(?:'s)?(?: of| in)?|"
        r"Associate(?:'s)?(?: of| in)?"
        r")(?=\s|$)"
    )
    institution_words = r"\b(University|College|Institute|School|Academy|Polytechnic)\b"
    results = []

    for line in education_lines:
        if not degree_start.search(line):
            continue

        cleaned = re.sub(r"\s+", " ", line).strip()
        cleaned = re.sub(r"\s*;\s*GPA\s*:\s*[0-9.]+.*$", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*\|\s*GPA\s*:\s*[0-9.]+.*$", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+GPA\s*:\s*[0-9.]+.*$", "", cleaned, flags=re.IGNORECASE)

        split_match = re.match(r"(?P<degree>.+?)(?:\s*[|—–-]\s*|,\s+)(?P<institution>.+)$", cleaned)
        if not split_match:
            continue

        degree = split_match.group("degree").strip(" ,;|-—–")
        institution = split_match.group("institution").strip(" ,;|-—–")
        institution = re.sub(r"\s*;\s*.*$", "", institution).strip(" ,;|-—–")

        if not re.search(institution_words, institution):
            continue

        results.append(Education(
            degree=degree,
            institution=institution,
            year=None,
            gpa=None,
        ))

    return results


def extract_experience(text: str) -> list[Experience]:
    """Extract work experience using title/company patterns."""
    results = []
    # Common job title keywords
    title_keywords = [
        "engineer", "analyst", "developer", "scientist", "manager", "architect",
        "intern", "consultant", "specialist", "researcher", "lead", "director",
        "associate", "fellow"
    ]
    # Date patterns for duration
    duration_pattern = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?\.?\s*\d{4}\s*[-–—to]+\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?\.?\s*(\d{4}|Present)"

    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if any(kw in line.lower() for kw in title_keywords) and len(line) < 120:
            # Parse title | company format
            parts = re.split(r"\s*[\|•—–]\s*", line)
            title = parts[0].strip() if parts else line
            company = parts[1].strip() if len(parts) > 1 else "Unknown"

            # Look for duration
            context = " ".join(lines[i:i+3])
            dur_match = re.search(duration_pattern, context, re.IGNORECASE)

            # Collect bullet points (next lines starting with • or -)
            bullets = []
            j = i + 1
            while j < len(lines) and j < i + 8:
                bl = lines[j].strip()
                if bl.startswith(("•", "-", "*", "·")) or (bl and bl[0].islower()):
                    bullets.append(bl.lstrip("•-*· ").strip())
                j += 1

            results.append(Experience(
                title=title,
                company=company,
                duration=dur_match.group(0) if dur_match else None,
                description=bullets[:4],
            ))
        i += 1
    return results[:6]  # Cap at 6 experiences


# ── Main Parser ──────────────────────────────────────────────────────────────

class ResumeParser:
    """End-to-end resume parsing pipeline."""

    def parse_text(self, text: str) -> ParsedResume:
        """Parse resume from plain text string."""
        return ParsedResume(
            name=extract_name(text),
            email=extract_email(text),
            phone=extract_phone(text),
            location=extract_location(text),
            skills=extract_skills(text),
            education=extract_education(text),
            experience=extract_experience(text),
            raw_text=text,
        )

    def parse_file(self, filepath: str) -> ParsedResume:
        """Parse resume from .txt file."""
        text = Path(filepath).read_text(encoding="utf-8")
        return self.parse_text(text)

    def batch_parse(self, filepaths: list[str]) -> list[ParsedResume]:
        """Parse multiple resume files."""
        results = []
        for fp in filepaths:
            try:
                results.append(self.parse_file(fp))
                print(f"✓ Parsed: {fp}")
            except Exception as e:
                print(f"✗ Failed: {fp} — {e}")
        return results


# ── CLI ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    sample_resume = """
    John Smith
    john.smith@email.com | +1 (555) 123-4567 | San Francisco, CA

    EDUCATION
    M.S. Computer Science — Stanford University, 2023 | GPA: 3.9
    B.S. Software Engineering — UC Berkeley, 2021

    EXPERIENCE
    Senior ML Engineer | Google — Mountain View, CA
    Jan 2023 – Present
    • Built RAG pipeline using FAISS and OpenAI APIs achieving 90% accuracy
    • Developed FastAPI backend serving 50K requests/day
    • Containerized services using Docker and Kubernetes

    Data Analyst | Meta
    Jun 2021 – Dec 2022
    • Built Power BI dashboards for 15M+ user analytics
    • Wrote optimized SQL queries reducing load time by 40%

    SKILLS
    Python, SQL, TensorFlow, PyTorch, FastAPI, Docker, AWS, Snowflake, Power BI
    """

    parser = ResumeParser()
    result = parser.parse_text(sample_resume)
    print(result.to_json())
