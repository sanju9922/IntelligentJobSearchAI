# Dependency compatibility and external service limits

Reviewed 2026-12-18. `requirements.txt` pins packages actually used by the current phases; add more pinned packages only when their phase is implemented and tested.

| Component | Decision | Constraint / operating note |
|---|---|---|
| Python | 3.12+ | Current environment is Python 3.13.1; all current pins installed and tested there. |
| Streamlit | 1.68.0 | Local interface; bind to localhost. Streamlit is not user authentication. |
| Pydantic | 2.14.4 | V2 model APIs used; do not mix v1 imports. |
| pytest | 9.0.2 | Offline unit tests; pytest-asyncio is pinned for future async adapters. |
| python-dotenv | 1.2.4 | Loads local `.env`; meets the minimum required by Crawl4AI's dependency tree. |
| pypdf | 7.4.1 | Pure-Python text extraction; scanned-image PDFs require a separately configured OCR engine and are reported as unreadable here. |
| NumPy | 2.2.5 | Direct pin for checked vector similarity operations; avoids relying on Streamlit's transitive dependency. |
| Google Gen AI SDK | 3.11.1 | Official SDK v3. The embedding adapter uses documented `models.embed_content`; pins the Gemini API to `v1beta` because the configured embedding model is served there. The SDK v3 default is `v1` and its HTTP backend is `httpx2`. |
| LangGraph | 1.3.4 | Python >=3.11; SQLite saver 3.2.0 persists local checkpoints. Suitable for local/lightweight use, not a multi-host job queue. Strict MessagePack mode is enabled. |
| Embeddings | Phase 4 optional | `gemini-embedding-001` remains available for text-only use and supports semantic-similarity task type. Model is configurable; API quotas are account/project dependent; an explicit per-session consent and a local daily request budget guard usage. |
| Public ATS boards | Phase 3 | Greenhouse's public Job Board API, Lever's published postings API, and Ashby's public job-posting API are implemented. Board tokens/site slugs are required; none is a universal job search. |
| JobSpy | 1.5.0 | Searches selected public boards in bounded result batches; no proxy use. Search requests may be blocked or unavailable and are reported per query/site. |
| DDGS | 9.16.1 | Metasearch finds public career-page URLs; rankings are not job-feed completeness guarantees. |
| Crawl4AI | 0.9.6 | Locally installed Playwright Chromium renders permitted public pages (`python -m playwright install chromium`). Do not run Crawl4AI's stealth/undetected setup. RecruitAI checks robots.txt and extracts only schema.org `JobPosting` data; no login/CAPTCHA/anti-bot bypass. |
| Public ATS boards | Phase 3 | Greenhouse, Lever, and Ashby APIs remain optional inputs for known employer board identifiers. |

Google's current model catalog lists `gemini-3-flash-preview`, which is a preview, not a durable model guarantee. It remains configurable; text-generation workflows are not enabled yet. Check Google's model catalog and the API project's enabled models at deployment time. The official Python SDK v3 documents `models.embed_content`; the embedding adapter pins its API version and keeps the specific model configurable.

Greenhouse board endpoints export publicly visible board/job data; Lever's documented postings endpoint returns published postings for a named site and does not offer cross-company full-text search; Ashby's endpoint returns public postings for a specified job board. Board slugs are not discoverable through these APIs in general. JobSpy and metasearch provide broader coverage but remain dependent on source availability, search terms, platform access, and result limits. Career-page crawling fails closed when robots.txt cannot be read and only turns structured `JobPosting` data into records. Search snippets alone are never persisted as verified active jobs. No available source provides a complete inventory of all live vacancies.

## Verification links

- [Google model catalog](https://ai.google.dev/gemini-api/docs/models)
- [Google Gen AI Python SDK](https://googleapis.github.io/python-genai/)
- [Google embeddings documentation](https://ai.google.dev/gemini-api/docs/embeddings)
- [LangGraph persistence](https://langchain-ai.github.io/langgraph/concepts/persistence/)
- [LangGraph SQLite checkpoint package](https://pypi.org/project/langgraph-checkpoint-sqlite/)
- [pypdf package and text extraction](https://pypi.org/project/pypdf/)
- [Greenhouse API overview](https://support.greenhouse.io/hc/en-us/articles/10568627186203-Greenhouse-API-overview)
- [Lever postings API documentation](https://github.com/Lever/postings-api)
- [Ashby public job-posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)
- [JobSpy on PyPI](https://pypi.org/project/python-jobspy/)
- [DDGS source and API](https://github.com/deedy5/ddgs)
- [Crawl4AI documentation](https://docs.crawl4ai.com/)
