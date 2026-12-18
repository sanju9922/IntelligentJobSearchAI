# Database design

SQLite is the initial source of truth. IDs are opaque text UUIDs, timestamps are UTC ISO-8601 text, structured payloads are JSON text, and foreign keys are enforced. `schema_migrations` stores applied integer versions. Migration 1 is the auditable initial schema in `src/recruitai/infrastructure/database/schema.py`.

## Relationship map

```mermaid
erDiagram
  users ||--o| candidate_profiles : owns
  candidate_profiles ||--o{ resumes : has
  resumes ||--o{ resume_evidence : supports
  candidate_profiles ||--o{ candidate_skills : demonstrates
  jobs ||--o{ job_sources : discovered_from
  jobs ||--o{ job_requirements : requires
  candidate_profiles ||--o{ job_matches : receives
  jobs ||--o{ job_matches : ranked_as
  job_matches ||--o{ match_evidence : explains
  candidate_profiles ||--o{ applications : tracks
  jobs ||--o{ applications : applied_to
  users ||--o| recruiters : owns
  recruiters ||--o{ recruiter_jobs : creates
  recruiter_jobs ||--o{ recruiter_candidates : reviews
  resumes ||--o{ recruiter_candidates : submitted_as
  recruiter_candidates ||--o| candidate_evaluations : evaluated_by
  workflow_executions ||--o{ workflow_checkpoints : resumes_from
```

## Tables

`users`, `candidate_profiles`, `candidate_skills`, `resumes`, and `resume_evidence` store identity and candidate facts; resume evidence is retained separately so every claim can point back to document text. `jobs`, `job_requirements`, `job_sources`, and `job_embeddings` store normalized postings, provenance, and cached vectors. `job_matches` plus `match_evidence` store explainable results. `applications` stores the candidate lifecycle. `recruiters`, `recruiter_jobs`, `recruiter_candidates`, and `candidate_evaluations` support human review. `workflow_executions` and `workflow_checkpoints` support recovery. `feedback` and `audit_logs` support evaluation and accountability.

## Constraints and query patterns

- Canonical job URL is unique; candidate + job is unique for match and application.
- Skills and job requirements have normalized names; requirement type distinguishes required/preferred.
- Scores and confidence values have range checks; application status is constrained.
- Indexed access patterns include active/recent jobs, candidate matches ordered by score, application status, and workflow status/update time.
- Large resume files stay in private local storage; only their path/hash and structured extracted data belong in SQLite.

## Migration policy

Never edit an already released migration. Add migration N+1, make it transactional, and test upgrade from the previous schema. SQLite cannot alter every constraint in place; rebuild affected tables carefully when needed.
