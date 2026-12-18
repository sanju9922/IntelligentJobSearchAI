# Ordered implementation plan

1. **Phase 0 — Architecture:** design records, trust boundaries, evaluation plan, and constrained external integrations. Completed.
2. **Phase 1 — Foundation:** configuration, logging, SQLite migration/repositories, domain records, and navigable local UI. Completed.
3. **Phase 2 — Resume intelligence:** secure PDF ingestion, deterministic text extraction, evidence-aware skill parsing, and profile review/edit UI. Completed for text-based PDFs; scanned OCR and richer work-history extraction remain.
4. **Phase 3 — Job discovery:** provider contracts, Greenhouse/Lever/Ashby APIs, JobSpy cross-board search, DDGS career-page discovery, robots-aware Crawl4AI JSON-LD extraction, URL canonicalization, content deduplication, and per-source isolation are implemented. User-provided arbitrary URL extraction and expiry verification remain.
5. **Phase 4 — Matching:** skill alias normalization, preference filters, optional cached/batched Gemini embeddings, transparent weighted score, and persistent evidence records. Experience-duration extraction and richer semantic retrieval remain.
6. **Phase 5 — Workflow orchestration:** core candidate discovery graph is complete. LangGraph state, SQLite checkpoints, idempotent retry by execution ID, per-source/per-job failure handling, UI integration, and workflow tests are implemented. Parsing inside the graph, model evaluation, and recruiter graphs remain.
7. **Phase 6 — Candidate experience:** recommendation explanations are present in discovery; application tracking is implemented. Skill-gap dashboard and evidence-grounded resume suggestions remain.
8. **Phase 7 — Recruiter experience:** job criteria editor, bulk ingestion, evidence comparison, human shortlist, and exports remain.
9. **Phase 8 — Quality and delivery:** evaluation dataset/metrics, broader security review, Docker run verification, and remaining integration tests.

Tests run without external API credentials. Do not report evaluation accuracy until a labelled dataset has been evaluated.
