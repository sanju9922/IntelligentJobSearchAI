"""Streamlit shell for RecruitAI. Product workflows are added in later phases."""

from __future__ import annotations

import streamlit as st
import json
import logging
from datetime import UTC, datetime

from config import Settings
from src.recruitai.candidate.models import CandidateSkill, EvidenceLevel
from src.recruitai.candidate.repository import CandidateRepository
from src.recruitai.candidate.resume_repository import ResumeRepository
from src.recruitai.candidate.service import CandidateService
from src.recruitai.applications.repository import ApplicationRepository
from src.recruitai.applications.service import ApplicationService
from src.recruitai.discovery.repository import JobRepository
from src.recruitai.discovery.service import DiscoveryService
from src.recruitai.discovery.sources.ashby_source import AshbySource
from src.recruitai.discovery.sources.base import DiscoveryQuery
from src.recruitai.discovery.sources.greenhouse_source import GreenhouseSource
from src.recruitai.discovery.sources.lever_source import LeverSource
from src.recruitai.discovery.sources.jobspy_source import JobSpySource
from src.recruitai.discovery.sources.search_source import CareerSearchSource
from src.recruitai.discovery.models import JobRecord
from src.recruitai.matching.ranking import rank_job
from src.recruitai.matching.repository import MatchRepository
from src.recruitai.matching.embeddings import EmbeddingService, GeminiEmbeddingProvider
from src.recruitai.agents.workflow import CandidateDiscoveryWorkflow
from src.recruitai.infrastructure.database.connection import Database
from src.recruitai.infrastructure.database.migrations import migrate
from src.recruitai.infrastructure.storage.file_storage import LocalFileStorage
from src.recruitai.shared.logging import configure_logging
from src.recruitai.shared.exceptions import RecruitAIError
from src.recruitai.shared.enums import ApplicationStatus


st.set_page_config(page_title="RecruitAI", page_icon="RA", layout="wide")
settings = Settings.from_env()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


def table_records(value):
    return value.to_dict("records") if hasattr(value, "to_dict") else list(value)


@st.cache_resource
def get_candidate_service():
    database = Database(settings.database_path)
    migrate(database)
    database.execute(
        "INSERT OR IGNORE INTO users(id,email,role,created_at) VALUES('local-candidate','local-candidate@localhost','candidate',strftime('%Y-%m-%dT%H:%M:%fZ','now'))"
    )
    service = CandidateService(
        CandidateRepository(database),
        ResumeRepository(database),
        LocalFileStorage(settings.data_dir / "resumes", settings.max_upload_mb * 1024 * 1024),
    )
    job_repository = JobRepository(database)
    discovery = DiscoveryService([JobSpySource(), CareerSearchSource(), GreenhouseSource(), LeverSource(), AshbySource()], job_repository)
    applications = ApplicationService(ApplicationRepository(database))
    matches = MatchRepository(database)
    workflow = CandidateDiscoveryWorkflow(
        database, CandidateRepository(database), discovery, job_repository, matches,
        settings.data_dir / "cache" / "workflow-checkpoints.sqlite3",
    )
    return database, service, discovery, applications, matches, workflow


database, candidate_service, discovery_service, application_service, match_repository, discovery_workflow = get_candidate_service()
job_count = database.scalar("SELECT COUNT(*) FROM jobs") or 0
profile_count = database.scalar("SELECT COUNT(*) FROM candidate_profiles") or 0

st.title("RecruitAI")
st.caption("Local-first recruitment intelligence. Recommendations support people; they do not make hiring decisions.")
workspace = st.sidebar.radio("Workspace", ["Candidate Dashboard", "Discover Jobs", "Resume Intelligence", "Skill Gap Analysis", "Application Tracker", "Recruiter Workspace", "System Settings"])

if workspace == "Candidate Dashboard":
    st.header("Candidate workspace")
    left, right = st.columns(2)
    left.metric("Jobs saved locally", job_count)
    right.metric("Candidate profiles", profile_count)
    st.info("Recommendations are support for human judgment, not automated decisions.")
    profile = candidate_service.get_profile("candidate:local-candidate")
    if profile:
        match_count = database.scalar("SELECT COUNT(*) FROM job_matches WHERE candidate_id=?", (profile.id,)) or 0
        top_count = database.scalar("SELECT COUNT(*) FROM job_matches WHERE candidate_id=? AND score>=70", (profile.id,)) or 0
        one, two = st.columns(2)
        one.metric("Ranked jobs", match_count)
        two.metric("Evidence scores 70+", top_count)
elif workspace == "Resume Intelligence":
    st.header("Resume intelligence")
    uploaded = st.file_uploader("Upload a text-based PDF resume", type=["pdf"], max_upload_size=settings.max_upload_mb)
    candidate_name = st.text_input("Name shown on your profile (optional)", max_chars=150, help="If left blank, RecruitAI uses the uploaded filename. You can edit the name after processing.")
    if uploaded and st.button("Parse resume", type="primary"):
        try:
            profile, resume_id, created = candidate_service.ingest_resume(
                user_id="local-candidate",
                display_name=candidate_name,
                filename=uploaded.name,
                content=uploaded.getvalue(),
            )
            st.session_state["candidate_profile_id"] = profile.id
            st.success("Resume processed." if created else "This resume was already processed; profile refreshed.")
            st.caption(f"Resume record: {resume_id}")
        except RecruitAIError as exc:
            st.error(str(exc))
        except Exception as exc:
            logger.exception("Resume ingestion failed")
            st.error(f"Resume could not be processed ({type(exc).__name__}). Check that it is a readable PDF, then try again.")
    profile_id = st.session_state.get("candidate_profile_id", "candidate:local-candidate")
    profile = candidate_service.get_profile(profile_id)
    if profile:
        st.subheader("Review extracted profile")
        st.write(f"**Candidate:** {profile.display_name}")
        if profile.skills:
            rows = [
                {"Skill": item.name, "Normalized skill": item.normalized_name, "Evidence level": item.evidence_level.value,
                 "Resume evidence": item.evidence[0].source_text if item.evidence else ""}
                for item in profile.skills
            ]
            edited = st.data_editor(
                rows,
                hide_index=True,
                disabled=["Resume evidence", "Normalized skill"],
                column_config={"Evidence level": st.column_config.SelectboxColumn(options=[level.value for level in EvidenceLevel if level != EvidenceLevel.NOT_FOUND])},
                key="candidate_skills_editor",
            )
            if st.button("Save profile corrections"):
                original = {item.normalized_name: item for item in profile.skills}
                updated_skills = []
                for row in table_records(edited):
                    normalized = row["Normalized skill"].strip().lower()
                    previous = original.get(normalized)
                    updated_skills.append(CandidateSkill(
                        name=row["Skill"].strip(), normalized_name=normalized,
                        evidence_level=EvidenceLevel(row["Evidence level"]),
                        evidence=previous.evidence if previous else [],
                    ))
                candidate_service.save_profile(profile.model_copy(update={"skills": updated_skills, "updated_at": datetime.now(UTC)}))
                st.success("Profile corrections saved.")
        else:
            st.info("No known technical skills were confidently found. Review the resume and add accurate skills after a later profile editor enhancement.")
        with st.expander("Education, experience, and projects extracted from headings"):
            with st.form("profile_sections_form"):
                education = st.data_editor(profile.education, num_rows="dynamic", key="education_editor")
                experience = st.data_editor(profile.experience, num_rows="dynamic", key="experience_editor")
                projects = st.data_editor(profile.projects, num_rows="dynamic", key="projects_editor")
                if st.form_submit_button("Save section corrections"):
                    candidate_service.save_profile(profile.model_copy(update={
                        "education": table_records(education), "experience": table_records(experience), "projects": table_records(projects),
                        "updated_at": datetime.now(UTC),
                    }))
                    st.success("Profile section corrections saved.")
elif workspace == "Discover Jobs":
    st.header("Search current job postings")
    st.caption("RecruitAI searches selected job boards and public career pages, then ranks saved results against your resume. No service indexes every vacancy, so coverage is broad but not exhaustive.")
    profile = candidate_service.get_profile(st.session_state.get("candidate_profile_id", "candidate:local-candidate"))
    suggested_terms = []
    if profile:
        skill_names = [skill.name for skill in profile.skills]
        if skill_names:
            suggested_terms = [f"{skill_names[0]} developer", f"{skill_names[0]} engineer"]
            if len(skill_names) > 1:
                suggested_terms.append(f"{skill_names[1]} {skill_names[0]} developer")
        elif profile.experience:
            first_experience = profile.experience[0].get("text", "").strip()
            if 3 < len(first_experience) <= 80:
                suggested_terms = [first_experience]
    if profile and not suggested_terms:
        st.info("No skills or role titles were extracted from this resume. Add the job titles you want to search for below.")
    external_embedding_consent = False
    if settings.external_ai_enabled and settings.gemini_api_key:
        st.warning("If you opt in below, a summary of your profile and each job description will be sent to Google Gemini for embedding comparison. Do not proceed unless you consent.")
        external_embedding_consent = st.checkbox("I consent to sending this profile and job text to Gemini for semantic matching.")
    with st.form("discovery_form"):
        roles = st.text_input("Job titles or searches (comma separated)", value=", ".join(suggested_terms[:3]))
        location = st.text_input("Preferred location", value="")
        available_sites = ["indeed", "linkedin", "google", "zip_recruiter", "glassdoor", "seek", "naukri", "hellowork", "bayt", "bdjobs"]
        search_sites = st.multiselect("Job search sites", available_sites, default=available_sites, help="All supported public search sites are enabled initially. A board may limit or block results.")
        max_results = st.slider("Results per search site and search term", min_value=10, max_value=100, value=30, step=10)
        web_search_enabled = st.checkbox("Also search public career pages (slower; follows robots.txt)", value=True)
        with st.expander("Optional employer board lists"):
            greenhouse = st.text_input("Greenhouse board tokens (comma separated)")
            lever = st.text_input("Lever company site slugs (comma separated)")
            ashby = st.text_input("Ashby job board names (comma separated)")
        names = st.text_area("Optional company names, one per line as board-token=display-name")
        discover = st.form_submit_button("Find and rank jobs for my resume", type="primary")
    if discover:
        company_names = {}
        for line in names.splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                company_names[key.strip()] = value.strip()
        query = DiscoveryQuery(
            greenhouse_boards=tuple(value.strip() for value in greenhouse.split(",") if value.strip()),
            lever_sites=tuple(value.strip() for value in lever.split(",") if value.strip()),
            ashby_boards=tuple(value.strip() for value in ashby.split(",") if value.strip()),
            company_names=company_names,
            role_terms=tuple(value.strip() for value in roles.split(",") if value.strip()),
            location=location.strip() or None,
            search_sites=tuple(search_sites),
            max_results_per_search=max_results,
            web_search_enabled=web_search_enabled,
        )
        with st.spinner("Checking configured public boards and preparing recommendations..."):
            if profile:
                summary = discovery_workflow.run(profile.id, query)
                st.success(f"Workflow {summary['status'].lower()}: saved {len(summary['job_ids'])} postings and ranked {len(summary['matched_job_ids'])}.")
                st.caption(f"Execution ID: {summary['execution_id']} (resumable checkpoint stored locally)")
                for error in summary["errors"]:
                    st.warning(f"{error.get('stage', 'source')} ({error.get('board', '*')}): {error['error']}")
            else:
                result = discovery_service.discover(query)
                st.success(f"Saved {len(result.jobs)} postings. Add a resume profile to rank them.")
                for error in result.errors:
                    st.warning(f"{error.source_name} ({error.board}): {error.message}")
    profile = candidate_service.get_profile(st.session_state.get("candidate_profile_id", "candidate:local-candidate"))
    if profile:
        pending = database.execute(
            "SELECT id,status,state_json FROM workflow_executions WHERE workflow_type='candidate_discovery' AND status IN ('PARTIAL','FAILED') ORDER BY updated_at DESC LIMIT 20"
        ).fetchall()
        pending = [row for row in pending if json.loads(row["state_json"]).get("candidate_id") == profile.id]
        if pending:
            chosen = st.selectbox("Incomplete discovery run", [row["id"] for row in pending], key="resume_workflow_id")
            if st.button("Resume selected run"):
                saved = next(row for row in pending if row["id"] == chosen)
                state = json.loads(saved["state_json"])
                try:
                    resumed = discovery_workflow.run(profile.id, DiscoveryQuery(**state["query"]), chosen)
                    st.success(f"Workflow {resumed['status'].lower()}: ranked {len(resumed['matched_job_ids'])} postings.")
                except Exception as exc:
                    st.error(f"Workflow could not resume: {type(exc).__name__}")
    rows = database.execute(
        "SELECT j.id,j.title,j.company,j.location,j.employment_type,j.seniority,j.canonical_url,j.description,j.publication_date,j.last_verified_at,j.updated_at, "
        "COALESCE((SELECT group_concat(DISTINCT source_name) FROM job_sources WHERE job_id=j.id),'unknown') AS source_name "
        "FROM jobs j WHERE j.status='ACTIVE' ORDER BY j.updated_at DESC LIMIT 100"
    ).fetchall()
    semantic_scores = [None] * len(rows)
    if profile and external_embedding_consent and rows:
        provider = None
        try:
            provider = GeminiEmbeddingProvider(settings.gemini_api_key)
            embedder = EmbeddingService(database, provider, settings.embedding_model, settings.daily_ai_request_budget)
            embedding_jobs = [JobRecord(
                title=row["title"], company=row["company"], description=row["description"],
                canonical_url=row["canonical_url"], source_url=row["canonical_url"], source_name=row["source_name"],
            ) for row in rows]
            semantic_scores = embedder.similarities(profile, embedding_jobs)
        except RecruitAIError as exc:
            st.info(f"Gemini embeddings are unavailable; showing deterministic scores: {exc}")
        except Exception as exc:
            st.info(f"Gemini embeddings are unavailable; showing deterministic scores ({type(exc).__name__}).")
        finally:
            if provider:
                provider.close()
    for index, row in enumerate(rows):
        with st.container(border=True):
            st.subheader(f"{row['title']} - {row['company']}")
            st.caption(f"{row['location'] or 'Location not provided'} | {row['employment_type'] or 'Employment type not listed'} | {row['source_name']} | posted {row['publication_date'] or 'date not listed'} | last seen {row['updated_at']}")
            st.write(row["description"][:500] + ("..." if len(row["description"]) > 500 else ""))
            if profile:
                try:
                    assessment = rank_job(profile, JobRecord(
                        title=row["title"], company=row["company"], location=row["location"],
                        employment_type=row["employment_type"], seniority=row["seniority"],
                        description=row["description"], canonical_url=row["canonical_url"],
                        source_url=row["canonical_url"], source_name=row["source_name"],
                    ), semantic_similarity=semantic_scores[index])
                    match_repository.save(profile.id, row["id"], assessment)
                    st.metric("Evidence-based compatibility", f"{assessment.overall_score:.0f}/100", delta="Eligible" if assessment.eligible else "Preference filter")
                    with st.expander("Why this score?"):
                        st.write(assessment.explanation)
                        st.dataframe([item.model_dump(mode="json") for item in assessment.evidence], hide_index=True, use_container_width=True)
                except Exception as exc:
                    st.warning(f"This posting could not be scored: {type(exc).__name__}")
            st.link_button("Open original posting", row["canonical_url"])
            if profile and st.button("Save to application tracker", key=f"save-job-{row['id']}"):
                application_service.save_discovered(profile.id, row["id"])
                st.success("Saved as discovered. RecruitAI will not submit an application.")
elif workspace == "Skill Gap Analysis":
    st.header("Skill gap analysis")
    st.info("Evidence-based job comparison will be enabled when matching is implemented. A skill absent from the resume will be labelled as not found, not as a missing ability.")
elif workspace == "Application Tracker":
    st.header("Application tracker")
    profile = candidate_service.get_profile(st.session_state.get("candidate_profile_id", "candidate:local-candidate"))
    if not profile:
        st.info("Upload a resume in Resume Intelligence before saving discovered jobs here.")
    else:
        records = application_service.repository.list_for_candidate(profile.id)
        if records:
            st.dataframe(records, use_container_width=True, hide_index=True)
            selected_id = st.selectbox("Application record", [row["id"] for row in records])
            current = next(row["status"] for row in records if row["id"] == selected_id)
            statuses = [status.value for status in ApplicationStatus]
            target = st.selectbox("Set status", statuses, index=statuses.index(current))
            notes = st.text_area("Notes")
            if st.button("Update application status"):
                try:
                    application_service.transition(selected_id, ApplicationStatus(target), notes)
                    st.success("Application updated.")
                except RecruitAIError as exc:
                    st.error(str(exc))
        else:
            st.info("No applications saved yet. Discover jobs and save opportunities to track them.")
elif workspace == "Recruiter Workspace":
    st.header("Recruiter workspace")
    st.info("Recruiter job analysis, resume review, and evidence comparisons are introduced in a later phase.")
else:
    st.header("Local system settings")
    st.write(f"Database: `{settings.database_path}`")
    st.write(f"External AI processing: {'enabled' if settings.external_ai_enabled else 'disabled'}")
    st.write(f"Gemini configured: {'yes' if settings.gemini_api_key else 'no'}")
    st.caption("API secrets are never displayed.")
