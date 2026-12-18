# Agent workflows

## Current candidate discovery graph

The current LangGraph workflow is a deterministic candidate job-discovery pipeline. It does not use an LLM. The candidate profile and job records stay in the application database; graph state holds IDs, search parameters, status, and safe error summaries only.

```mermaid
flowchart TD
  A[Start] --> B[Load profile]
  B -->|Profile exists| C[Discover from configured boards]
  B -->|No profile| E[Finalize with error]
  C -->|Jobs found| D[Rank each job and save evidence]
  C -->|No jobs| E
  D --> E[Persist summary and finish]
```

### Node responsibilities

| Node | Work | Durable effect |
| --- | --- | --- |
| `load_profile` | Check the candidate profile exists | Store profile-ready checkpoint |
| `discover` | Search selected JobSpy boards, search-engine results plus robots-aware Crawl4AI career-page extraction, and optional Greenhouse/Lever/Ashby boards; isolate source errors | Upsert normalized jobs and source provenance; store job IDs |
| `rank` | Score each job independently using deterministic evidence matching | Upsert match scores and evidence; record per-job errors |
| `finalize` | Choose `COMPLETED` or `PARTIAL` and write a summary | Update workflow execution and final checkpoint |

## State definition

`CandidateDiscoveryState` contains:

- `execution_id`: unique durable workflow run ID.
- `candidate_id`: local profile key.
- `query`: JSON-safe board names and search filters.
- `profile_ready`: whether a profile was found.
- `job_ids`: normalized jobs persisted by discovery.
- `matched_job_ids`: jobs with persisted scores.
- `errors`: stage/source/job and concise error type.
- `status`: `RUNNING`, `COMPLETED`, `PARTIAL`, or `FAILED`.

Resume text, API keys, and full job descriptions are not placed in graph state. Detailed profiles, jobs, scores, and evidence are stored in domain tables.

## Routing and failure handling

- Missing profile goes to finalization with a recorded profile error.
- Discovery runs only after a profile check; adapters isolate their own failures.
- No discovered jobs skips ranking and completes cleanly unless a source failed.
- Each job is ranked in its own exception boundary, so one bad record does not abort the batch.
- Any source or record errors produce `PARTIAL`; no errors produce `COMPLETED`.
- Unexpected graph failures set the execution to `FAILED`, record the exception type, and re-raise for visible UI feedback.
- The discovery screen runs this workflow when a resume profile exists. Without a profile it can still save discovered listings.

## Persistence, idempotency, and retry

- App execution state is stored in SQLite `workflow_executions`; named node snapshots are stored in `workflow_checkpoints`.
- LangGraph's SQLite saver writes its own checkpoint database under the local data cache directory. The `thread_id` is the RecruitAI execution ID.
- Checkpointed state contains identifiers and filters, not resume PII. Set `LANGGRAPH_STRICT_MSGPACK=true` to restrict checkpoint serialization.
- A caller may supply an execution ID. Reusing it with different input is rejected. Repeating a completed run returns the stored summary.
- Job ingestion and match persistence use unique constraints/upserts. If a run is partial, retrying its execution ID re-runs idempotent discovery and ranking; it does not create duplicate jobs or matches.
- SQLite checkpoints are intended for one local application instance. Multi-process deployment would need a shared checkpoint store and additional concurrency controls.

## Boundaries and next work

The current graph handles resume-profile existence, broad public-source discovery, deterministic ranking, persistence, and recovery metadata. Search terms are user-editable and can be suggested from demonstrated resume skills. Search coverage remains limited by each provider's indexing and result limits. The graph does not yet parse inside the graph, generate search plans with an LLM, tailor resumes, or run recruiter assessment. Those stages require their own typed inputs, tests, consent handling, and evidence validation before they are added.
