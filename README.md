# Resume Intelligence

A full-stack resume parsing and job-fit analysis project built with FastAPI and a polished browser UI.

The app extracts candidate details, skills, education, experience, and optional resume-to-job-description match insights from PDF, DOCX, TXT, or pasted resume text.

## Features

- Resume upload for PDF, DOCX, and TXT files
- Paste-text workflow for quick testing
- Rule-based extraction for names, locations, organizations, and resume structure
- Regex and taxonomy based extraction for email, phone, skills, education, and experience
- Skill grouping by category
- Profile strength scoring
- Job-description matching with matched and missing skills
- JSON export for parsed results
- FastAPI backend serving a responsive frontend from the same app

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | FastAPI, Pydantic, Uvicorn |
| Parsing | Rule-based NLP with optional spaCy enhancement |
| File parsing | PyMuPDF, python-docx |
| Frontend | HTML, CSS, JavaScript |
| API style | REST |

## Setup

```powershell
cd C:\Users\sumit\OneDrive\Documents\projects\resume-parser

py -3.12 -m venv .venv
.venv\Scripts\activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Run

```powershell
uvicorn api:app --reload --host 127.0.0.1 --port 8000
```

Open:

```text
http://127.0.0.1:8000
```

## API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | Web UI |
| `GET` | `/health` | Service status |
| `POST` | `/parse/text` | Parse pasted resume text |
| `POST` | `/parse/file` | Parse uploaded PDF, DOCX, or TXT |
| `POST` | `/match` | Parse resume text and compare with a job description |
| `GET` | `/skills/categories` | View tracked skill categories |

## Example Text Parse

```powershell
curl -X POST http://127.0.0.1:8000/parse/text `
  -H "Content-Type: application/json" `
  -d "{\"text\":\"John Smith\njohn@email.com\nPython FastAPI Docker AWS\",\"job_description\":\"Python FastAPI Docker\"}"
```

## Project Structure

```text
resume-parser/
  api.py              FastAPI app, file extraction, scoring, frontend serving
  parser.py           Resume parsing engine
  static/             Browser UI
  requirements.txt    Python dependencies
  README.md           Project guide
```

## Notes

This project is designed as a senior-level portfolio project because it includes a usable interface, API validation, multiple input formats, parsing logic, analysis scoring, and clean local deployment.
