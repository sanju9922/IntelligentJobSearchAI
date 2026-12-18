# Requirements and acceptance criteria

## Product boundaries

RecruitAI is a local-first decision-support application with separate Candidate and Recruiter workspaces. It may organize evidence and suggest next steps; it never decides to hire or reject. A person remains responsible for every consequential decision.

## Candidate requirements

- Upload a bounded-size PDF, parse it into an editable profile, and preserve a reference to source text for each factual claim.
- Search selected major job boards and public web results using editable resume-informed role terms; crawl career pages only when robots.txt allows it and extract structured JobPosting records. Coverage is broad but cannot be exhaustive. Record provenance, canonical URL, observed time, and verification status.
- Avoid duplicate jobs and clearly separate unknown vacancy status from verified active status.
- Filter deterministic constraints before semantic matching. Explain each score component and each match/missing/unverified item.
- Suggest resume wording only when linked to supplied evidence; require candidate approval before use.
- Track applications using the documented status lifecycle.

## Recruiter requirements

- Analyze and edit a job description before candidate comparison.
- Process multiple resumes independently; one failure must not stop the batch.
- Compare requirements against cited resume evidence. Use Demonstrated, Partial, Not found in document, and Human verification states.
- Permit a human shortlist and exportable evidence report. Never automatically reject or infer protected characteristics.

## System requirements

- Persist state locally in SQLite with migrations, constraints, indexes, and restart-safe workflows.
- Work without Gemini. Do not send resume content externally unless enabled and disclosed.
- Keep external failures isolated and resumable; validate provider inputs/outputs.
- Log operational events without logging secrets or raw resume text.
- All core tests run offline with mocked external services.

## Acceptance criteria

1. A valid PDF creates an editable candidate profile with evidence references; malformed and oversized files fail safely.
2. Reprocessing identical input is idempotent and does not duplicate profiles, jobs, or workflow stages.
3. Job recommendation reports include a deterministic breakdown and source evidence; score tests cover all configured weights and hard filters.
4. Missing evidence is labelled “not found in resume,” never asserted as lack of ability.
5. Resume suggestions link each changed statement to its original evidence and require explicit approval.
6. Recruiter comparisons are requirement-based, evidence-cited, and have no opaque hiring probability.
7. A stopped workflow resumes from persisted completed work; an individual source/model failure does not erase prior work.
8. Application status changes are validated and remain after restart.
9. Tests run without internet credentials; real-service checks are opt-in.
10. Documentation identifies which sources are live, conditional, unavailable, or dependent on user configuration.
