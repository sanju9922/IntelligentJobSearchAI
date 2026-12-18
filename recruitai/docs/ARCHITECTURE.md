# Architecture

## Shape

Start as a modular monolith: one Streamlit process, one local SQLite database, and Python modules divided by business responsibility. This avoids network services and deployment overhead while preserving seams for later PostgreSQL or a separate API.

```mermaid
flowchart TD
  UI[Streamlit workspaces] --> Services[Candidate / Recruiter / Discovery services]
  Services --> Domain[Validated domain models and matching rules]
  Services --> Repos[Repository interfaces]
  Repos --> DB[(SQLite: records, audit, workflows)]
  Services --> Sources[Public source adapters]
  Services --> AI[Optional Gemini client]
  Services --> Files[Local private file storage]
```

## Boundaries

- `candidate`, `recruiter`, `applications`: user-facing business concepts and their repositories.
- `discovery`: normalized job records and provider-independent ingestion.
- `matching`: deterministic filters, ranking, and traceable evidence (added in Phase 4).
- `agents`: orchestration only; domain decisions remain independently testable.
- `infrastructure`: SQLite, external clients, file storage, and provider adapters.
- `shared`: common enums, errors, logging, and small utilities.
- Streamlit calls services; it does not contain persistence rules or make AI decisions.

## Data flow

Input is validated at the boundary, converted into typed domain records, processed deterministically, persisted through repositories, and only then optionally enriched with Gemini. Source records retain source identity and time. User-facing evaluations are assembled from persisted evidence. External calls are behind adapters and can be disabled or mocked.

## Reliability

Use SQLite foreign keys, WAL, explicit transaction scopes, schema versions, idempotency keys/content hashes, bounded external concurrency, and persistent execution/checkpoint rows. A workflow step is committed before subsequent expensive work. Errors are recorded by source/record and do not invalidate successful records.

## Decisions and trade-offs

- Local SQLite gives a low-friction single-user starting point; it is not a multi-host concurrent database.
- Streamlit speeds up a local data-review UI; it is not a public multi-tenant security boundary.
- Deterministic score components improve repeatability; semantic and LLM evidence add nuance but can be costly and uncertain.
- Public ATS endpoints are more stable than broad scraping, but only cover employers using those systems.
- No server-side account system is included in the local-first foundation. Data is local to the OS account and machine.
