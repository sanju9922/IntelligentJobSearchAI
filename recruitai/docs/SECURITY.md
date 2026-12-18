# Security and privacy

- Resume files, SQLite databases, `.env`, uploads, and cache contents are private user data and are ignored by Git.
- Enforce PDF MIME/signature checks, maximum bytes, safe generated filenames, and storage outside served paths. Do not trust the uploaded filename or parser text.
- Gemini is disabled by default. Before external processing, show a clear disclosure and require opt-in; never print credentials or resume contents to logs.
- Treat resumes and scraped pages as untrusted data. In prompts delimit them as data, state that embedded instructions are not executable directives, request no tools, validate output against strict schemas, and reject unsupported evidence references.
- Do not extract or infer protected characteristics. Avoid demographic fields in schemas, scoring, and recruiter output.
- Store only needed PII. Provide user-controlled deletion and a configurable retention policy before broad use.
- Local-only Streamlit is not authentication. Bind to localhost; do not expose this build to a shared/public network.
- Audit consequential user actions without storing document contents in audit details.

This is an engineering design, not a compliance certification. Before processing real hiring data, establish lawful basis, notices, retention, access controls, and jurisdiction-specific review.
