"""Versioned initial schema. Kept as SQL to make migrations auditable."""

INITIAL_SCHEMA = """
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN ('candidate','recruiter')),
    created_at TEXT NOT NULL
);
CREATE TABLE candidate_profiles (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    display_name TEXT NOT NULL,
    profile_json TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);
CREATE TABLE resumes (
    id TEXT PRIMARY KEY,
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    content_sha256 TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    parsed_profile_json TEXT NOT NULL DEFAULT '{}',
    parse_status TEXT NOT NULL DEFAULT 'PENDING',
    created_at TEXT NOT NULL,
    UNIQUE(candidate_id, content_sha256)
);
CREATE TABLE resume_evidence (
    id TEXT PRIMARY KEY,
    resume_id TEXT NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    claim TEXT NOT NULL,
    category TEXT NOT NULL,
    source_text TEXT NOT NULL,
    page_number INTEGER,
    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1)
);
CREATE TABLE candidate_skills (
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    normalized_name TEXT NOT NULL,
    display_name TEXT NOT NULL,
    evidence_level TEXT NOT NULL CHECK (evidence_level IN ('DEMONSTRATED','MENTIONED','INFERRED')),
    PRIMARY KEY(candidate_id, normalized_name)
);
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    canonical_url TEXT NOT NULL UNIQUE,
    content_sha256 TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    location TEXT,
    employment_type TEXT,
    seniority TEXT,
    description TEXT NOT NULL,
    publication_date TEXT,
    last_verified_at TEXT,
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','EXPIRED','UNKNOWN')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE job_requirements (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    normalized_name TEXT NOT NULL,
    requirement_type TEXT NOT NULL CHECK (requirement_type IN ('REQUIRED','PREFERRED')),
    UNIQUE(job_id, normalized_name, requirement_type)
);
CREATE TABLE job_sources (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL,
    discovered_at TEXT NOT NULL,
    UNIQUE(job_id, source_name, source_url)
);
CREATE TABLE job_embeddings (
    content_sha256 TEXT NOT NULL,
    model_name TEXT NOT NULL,
    vector_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(content_sha256, model_name)
);
CREATE TABLE model_usage (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    model_name TEXT NOT NULL,
    operation TEXT NOT NULL,
    input_items INTEGER NOT NULL CHECK(input_items >= 0),
    input_characters INTEGER NOT NULL CHECK(input_characters >= 0),
    created_at TEXT NOT NULL
);
CREATE TABLE job_matches (
    id TEXT PRIMARY KEY,
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    score REAL NOT NULL CHECK (score BETWEEN 0 AND 100),
    breakdown_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(candidate_id, job_id)
);
CREATE TABLE match_evidence (
    id TEXT PRIMARY KEY,
    match_id TEXT NOT NULL REFERENCES job_matches(id) ON DELETE CASCADE,
    requirement TEXT NOT NULL,
    candidate_evidence TEXT,
    source_reference TEXT,
    outcome TEXT NOT NULL CHECK (outcome IN ('MATCH','PARTIAL','NOT_FOUND','VERIFY')),
    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1)
);
CREATE TABLE applications (
    id TEXT PRIMARY KEY,
    candidate_id TEXT NOT NULL REFERENCES candidate_profiles(id) ON DELETE CASCADE,
    job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    status TEXT NOT NULL CHECK (status IN ('DISCOVERED','SHORTLISTED','APPLIED','ASSESSMENT','INTERVIEW','OFFER','REJECTED','WITHDRAWN','IGNORED')),
    applied_at TEXT,
    notes TEXT NOT NULL DEFAULT '',
    resume_id TEXT REFERENCES resumes(id) ON DELETE SET NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(candidate_id, job_id)
);
CREATE TABLE recruiters (id TEXT PRIMARY KEY, user_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE, organization TEXT NOT NULL);
CREATE TABLE recruiter_jobs (id TEXT PRIMARY KEY, recruiter_id TEXT NOT NULL REFERENCES recruiters(id) ON DELETE CASCADE, title TEXT NOT NULL, description TEXT NOT NULL, requirements_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
CREATE TABLE recruiter_candidates (id TEXT PRIMARY KEY, recruiter_job_id TEXT NOT NULL REFERENCES recruiter_jobs(id) ON DELETE CASCADE, resume_id TEXT NOT NULL REFERENCES resumes(id) ON DELETE CASCADE, review_status TEXT NOT NULL DEFAULT 'PENDING', created_at TEXT NOT NULL, UNIQUE(recruiter_job_id, resume_id));
CREATE TABLE candidate_evaluations (id TEXT PRIMARY KEY, recruiter_candidate_id TEXT NOT NULL UNIQUE REFERENCES recruiter_candidates(id) ON DELETE CASCADE, evidence_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE workflow_executions (id TEXT PRIMARY KEY, workflow_type TEXT NOT NULL, status TEXT NOT NULL, input_hash TEXT NOT NULL, state_json TEXT NOT NULL DEFAULT '{}', error_text TEXT, started_at TEXT NOT NULL, updated_at TEXT NOT NULL, completed_at TEXT);
CREATE TABLE workflow_checkpoints (id TEXT PRIMARY KEY, execution_id TEXT NOT NULL REFERENCES workflow_executions(id) ON DELETE CASCADE, node_name TEXT NOT NULL, state_json TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(execution_id, node_name));
CREATE TABLE feedback (id TEXT PRIMARY KEY, candidate_id TEXT REFERENCES candidate_profiles(id) ON DELETE CASCADE, job_id TEXT REFERENCES jobs(id) ON DELETE CASCADE, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), comment TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE audit_logs (id TEXT PRIMARY KEY, actor_user_id TEXT REFERENCES users(id) ON DELETE SET NULL, action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, details_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
CREATE INDEX idx_jobs_status_updated ON jobs(status, updated_at);
CREATE INDEX idx_jobs_company_title ON jobs(company, title);
CREATE INDEX idx_requirements_name ON job_requirements(normalized_name);
CREATE INDEX idx_matches_candidate_score ON job_matches(candidate_id, score DESC);
CREATE INDEX idx_applications_candidate_status ON applications(candidate_id, status);
CREATE INDEX idx_workflows_status_updated ON workflow_executions(status, updated_at);
CREATE INDEX idx_resume_evidence_resume ON resume_evidence(resume_id);
CREATE INDEX idx_model_usage_provider_date ON model_usage(provider, created_at);
"""
