# TalentScreen

TalentScreen is an AI-assisted resume screening application. It accepts PDF and DOCX resumes, evaluates them against a job description with Google Gemini, ranks candidates using job-related scoring criteria, and presents structured reports in a Streamlit dashboard.

## Features

- Screen multiple PDF or DOCX resumes against a job description.
- Extract candidate skills and experience, and classify required skills with supporting evidence.
- Calculate weighted scores and rank candidates deterministically.
- Review screening history and individual reports.
- Validate file extensions, file sizes, and batch limits at the API boundary.
- Keep uploaded files in memory during screening; persist structured screening results in a local SQLite database.
- Use privacy-conscious error handling and logging.

## Architecture

```text
Streamlit frontend  ->  FastAPI backend  ->  Gemini service
                              |                   |
                              +---- SQLite <------+
```

- `frontend/` contains the Streamlit dashboard and HTTP client.
- `backend/api/` defines the FastAPI routes (`/screen`, `/history`, `/history/{session_id}`, and `/health`).
- `backend/services/` contains document parsing, Gemini integration, screening, skill classification, scoring, and ranking.
- `backend/models/` defines validated request, candidate, score, report, and history schemas.
- `backend/database/` persists screening metadata and structured reports to SQLite.
- `backend/config.py` loads settings from environment variables or the local `.env` file.
- `tests/` contains synthetic automated tests. `data/` and `uploads/` are runtime directories; their `.gitkeep` files preserve the directory structure.

## Technology stack

Python 3.10+, Streamlit, FastAPI, Pydantic, Google Gen AI SDK (Gemini), SQLite, pypdf, python-docx, Plotly, and pytest.

## Setup

1. Install Python 3.10 or newer.
2. Create and activate a virtual environment, then install dependencies:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   On macOS or Linux, activate with `source .venv/bin/activate`.

3. Create local configuration and add a Google AI Studio API key to `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```

   Set `GEMINI_API_KEY` in `.env`. You can also configure `GEMINI_MODEL`, `API_BASE_URL`, `MAX_FILE_SIZE_MB`, `MAX_UPLOAD_FILES`, and `CORS_ORIGINS`. Keep `.env` private; it is excluded by `.gitignore`.

4. Optionally check the local setup:

   ```powershell
   python check_setup.py
   ```

   `python check_setup.py --models` lists models available to the configured key. `python check_setup.py --ping` makes a small live Gemini request.

## Run the application

Start the backend from the project root:

```powershell
uvicorn backend.api.app:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

In a second terminal, activate the same virtual environment and start the frontend:

```powershell
streamlit run frontend/app.py
```

The dashboard opens at `http://localhost:8501`. Set `API_BASE_URL` in `.env` if the backend runs at another address. Configure `CORS_ORIGINS` with the frontend origins for your deployment.

## Tests

Run the automated test suite with:

```powershell
python -m pytest
```

Tests use synthetic resume content and mocked screening calls; they do not require a live Gemini request.

## Data and privacy

Do not commit `.env`, API credentials, real resumes, candidate contact information, or local screening databases. The repository ignores local databases and runtime contents of `data/` and `uploads/`, while retaining their `.gitkeep` placeholders. Configure production storage, access controls, and retention policies appropriately before handling real candidate data.
