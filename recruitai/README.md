# RecruitAI

RecruitAI is a local-first recruitment intelligence workbench for candidates and recruiters. It organizes job and resume evidence and supports human review. It does not make hiring or rejection decisions.

## Current delivery

Phase 0 design through the core of Phase 5 are implemented: SQLite foundation, evidence-aware extraction from text-based PDFs, Greenhouse/Lever/Ashby boards, cross-board search through JobSpy, metasearch plus robots-aware public career-page crawling through DDGS/Crawl4AI, explainable resume matching, application tracking, optional consent-based Gemini embedding comparisons, and a checkpointed LangGraph discovery workflow. Scanned PDF OCR, Gemini structured reasoning/tailoring, richer experience analysis, and recruiter review remain future work.

## Requirements and setup

Use Python 3.12 or newer. In this folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .env.example .env
python main.py init-db
streamlit run app.py
```

Open `http://localhost:8501`. The app runs with Gemini disabled. Playwright Chromium is used only for ordinary public-page rendering. Do not use stealth, proxies, or access-control workarounds; do not expose the app on a public interface.

## Configuration

Settings use environment variables; see `.env.example`. To enable external Gemini processing in a later phase, set `GEMINI_API_KEY` and explicitly set `RECRUITAI_EXTERNAL_AI_ENABLED=true` after reviewing the external data disclosure. Never commit `.env` or real resumes.

The default text model is configurable. As checked on 2026-12-18, Google's model catalog lists `gemini-3-flash-preview`; it is a preview identifier and may change. Set `RECRUITAI_GEMINI_MODEL` to a model enabled for your API project. Embedding model configuration defaults to `gemini-embedding-001`. No free quota is assumed.

## Database and tests

SQLite data defaults to `data/databases/recruitai.sqlite3`; schema version 1 is created by `python main.py init-db`. To run tests:

```powershell
python -m pytest
```

The tests use temporary SQLite databases and do not require internet or API credentials. Run them from the `recruitai/` directory so its pytest configuration is selected.

## Docker

Copy `.env.example` to `.env`, then run `docker compose up --build`. The port is bound to localhost and `data/` is persisted in the mounted volume.

## Documentation

See `docs/ARCHITECTURE.md`, `docs/REQUIREMENTS.md`, `docs/DATABASE_DESIGN.md`, `docs/AGENT_WORKFLOWS.md`, `docs/API_SPECIFICATION.md`, `docs/EVALUATION.md`, `docs/SECURITY.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/ARCHITECTURE_DECISIONS.md`, and `docs/DEPENDENCY_COMPATIBILITY.md`.

## Troubleshooting

- If `streamlit` is not found, activate the virtual environment and install requirements.
- If SQLite reports a locked database, close duplicate app instances and retry; WAL and a bounded busy timeout are enabled.
- Gemini is intentionally optional in this foundation. A missing key should not prevent local app startup.
- External embeddings remain disabled by default and require both the environment setting and an in-app consent checkbox. A configured daily request cap applies.
- Job coverage depends on selected boards, search-engine indexing, available descriptions, and each site's access rules. RecruitAI cannot guarantee an exhaustive list of open jobs or confirm that every index result remains active.
- The discovery form suggests search terms from explicit resume skills; edit these into desired job titles. Public career-page results are fetched only when the site's `robots.txt` permits crawling and a supported `JobPosting` record is exposed.
- Greenhouse board tokens, Lever site slugs, and Ashby board names remain optional additional sources. JobSpy is used without proxies or CAPTCHA/login/anti-bot bypass.
