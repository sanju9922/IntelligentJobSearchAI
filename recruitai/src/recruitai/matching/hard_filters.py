"""Explicit preference filters; do not infer seniority from arbitrary prose."""

import re
from src.recruitai.discovery.models import JobRecord
from src.recruitai.matching.models import MatchPreferences

SENIORITY_ORDER = {"intern": 0, "junior": 1, "entry": 1, "associate": 1, "mid": 2, "intermediate": 2, "senior": 3, "staff": 4, "principal": 5, "director": 6, "executive": 7}


def _job_seniority(job: JobRecord) -> str | None:
    structured = (job.seniority or "").casefold().strip()
    if structured in SENIORITY_ORDER:
        return structured
    for label in SENIORITY_ORDER:
        if re.search(rf"\b{label}\b", job.title.casefold()):
            return label
    return None


def filter_reasons(job: JobRecord, preferences: MatchPreferences) -> list[str]:
    reasons = []
    if job.company.casefold().strip() in {name.casefold().strip() for name in preferences.excluded_companies}:
        reasons.append("Company is on the candidate's exclusion list")
    location = (job.location or "").casefold()
    remote = any(term in location for term in ("remote", "work from home", "anywhere"))
    if preferences.remote_only and not remote:
        reasons.append("Job location is not explicitly marked remote")
    if preferences.location and not remote and location and preferences.location.casefold() not in location:
        reasons.append("Job location does not match the selected location")
    if preferences.allowed_employment_types and job.employment_type:
        allowed = {value.casefold() for value in preferences.allowed_employment_types}
        if job.employment_type.casefold() not in allowed:
            reasons.append("Employment type is outside the candidate's selected preferences")
    level = _job_seniority(job)
    maximum = preferences.maximum_seniority.casefold() if preferences.maximum_seniority else None
    if maximum and level and SENIORITY_ORDER.get(level, -1) > SENIORITY_ORDER.get(maximum, 100):
        reasons.append(f"Posting seniority ({level}) is above selected maximum ({maximum})")
    years = re.search(r"\b(?:at least|min(?:imum)?\s*)?(\d{1,2})\+?\s+years?(?:\s+of)?\s+(?:relevant\s+)?experience\b", job.description, re.I)
    if years and preferences.candidate_experience_years is not None:
        required = float(years.group(1))
        if preferences.candidate_experience_years < required:
            reasons.append(f"Posting asks for {required:g} years; supplied experience is {preferences.candidate_experience_years:g} years")
    return reasons
