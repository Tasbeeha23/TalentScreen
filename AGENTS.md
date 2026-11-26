# Repository Guidelines

## Project Structure & Module Organization

This repository is a Python scaffold for a resume-screening app. Backend code belongs in `backend/`: API routes in `backend/api/`, persistence in `backend/database/`, data models in `backend/models/`, business logic in `backend/services/`, and shared helpers in `backend/utils/`. The Streamlit UI belongs in `frontend/`. Keep automated tests in `tests/` and sample documents in `tests/sample_resumes/`. Runtime files belong in `uploads/` or `data/`; do not commit candidate data, generated databases, or uploaded resumes.

## Build, Test, and Development Commands

Use Python 3.10 or newer and install dependencies with `python -m pip install -r requirements.txt`. Copy `.env.example` to `.env` and set a valid `GEMINI_API_KEY` before using Gemini. Run `python check_setup.py` to check the interpreter, dependencies, and configuration. `python check_setup.py --models` lists models available to the configured key; `python check_setup.py --ping` makes a real API request.

Run the FastAPI backend with `uvicorn backend.api.app:app --reload`. Configure `CORS_ORIGINS` as a comma-separated list of allowed browser origins and `MAX_UPLOAD_FILES` for the batch file limit. Run tests with `python -m pytest`.

## Coding Style & Naming Conventions

Follow standard Python style: four-space indentation, `snake_case` for modules/functions/variables, and `PascalCase` for classes. Keep configuration centralized in `backend/config.py`; read secrets from environment variables and never hardcode credentials. Use `backend.utils.logger.get_logger()` for logs. Do not log candidate names, contact details, or resume text. No formatter or linter is configured; keep changes consistent with the surrounding code and use type hints for public interfaces.

## Testing Guidelines

Use pytest. Name test files `test_*.py` and test functions `test_*`. Cover parsing, upload validation, scoring behavior, API responses, and error handling as those components are implemented. Use synthetic resumes and avoid personal data in fixtures. No coverage target or CI workflow is currently configured.

## Commits & Pull Requests

No Git commit history or established message convention is available in this checkout. Use short, imperative commit subjects (for example, `Add PDF text extraction`). Pull requests should describe the behavior changed, list relevant checks, link related issues when applicable, and include screenshots for UI changes.

## Security & Configuration

Keep `.env` out of version control; `.gitignore` already excludes it. Share only `.env.example` with placeholder values. Preserve the privacy-safe logging rule and validate file type and size at the upload boundary when implementing uploads.
