# Internal API specification

Phase 1 is a local Streamlit application and does not expose a network API. These service-level contracts define the boundaries that later UI and API adapters must call.

| Service operation | Input | Output | Side effects |
|---|---|---|---|
| Save candidate profile | validated `CandidateProfile` | persisted profile ID | profile and normalized skill rows |
| Upsert discovered job | validated `JobRecord` | stable job ID | job and source provenance |
| Start discovery execution | candidate/search settings | execution ID and status | workflow row |
| Evaluate candidate/job | profile, normalized job, policy | typed score + evidence | match and evidence rows |
| Update application | application ID, permitted status transition | updated application | lifecycle row + audit event |
| Evaluate recruiter candidate | job criteria, resume evidence | per-requirement evidence result | evaluation row, no decision |

External services are never called from Streamlit rendering code. Adapters validate request and response schemas and return typed errors. Future HTTP endpoints must use authenticated local-only binding by default and must not expose resume data to the network.
