"""Reviewed skill aliases and cautious extraction from requirement text."""

import re
from src.recruitai.matching.models import JobRequirement, RequirementKind

ALIASES = {
    "postgresql": ("postgresql", "postgres"), "java": ("java",),
    "javascript": ("javascript", "js"), "typescript": ("typescript", "ts"),
    "rest api": ("rest api", "restful api", "restful services"),
    "kubernetes": ("kubernetes", "k8s"), "python": ("python",), "sql": ("sql",),
    "mysql": ("mysql",), "react": ("react",), "node.js": ("node.js", "nodejs"),
    "fastapi": ("fastapi",), "django": ("django",), "flask": ("flask",),
    "aws": ("aws", "amazon web services"), "azure": ("azure",), "gcp": ("gcp", "google cloud platform"),
    "docker": ("docker",), "git": ("git",), "pandas": ("pandas",), "numpy": ("numpy",),
    "machine learning": ("machine learning", "ml"), "excel": ("excel",),
}
PREFERRED_MARKERS = re.compile(r"\b(preferred|nice to have|bonus|a plus|desirable)\b", re.I)
REQUIRED_MARKERS = re.compile(r"\b(required|must have|minimum qualifications|basic qualifications|requirements)\b", re.I)


def normalize_skill(value: str) -> str:
    normalized = re.sub(r"\s+", " ", value.casefold().strip())
    for canonical, aliases in ALIASES.items():
        if normalized == canonical or normalized in aliases:
            return canonical
    return normalized


def _contains(text: str, phrase: str) -> bool:
    return bool(re.search(rf"(?<![\w+#.]){re.escape(phrase)}(?![\w+#.])", text, re.I))


def extract_job_requirements(description: str) -> list[JobRequirement]:
    found: dict[str, JobRequirement] = {}
    priority = {RequirementKind.UNSPECIFIED: 0, RequirementKind.PREFERRED: 1, RequirementKind.REQUIRED: 2}
    section_kind = RequirementKind.UNSPECIFIED
    for raw_line in description.splitlines():
        context = raw_line.strip(" \t-*•")[:2000]
        if not context:
            continue
        if len(context) < 100 and PREFERRED_MARKERS.search(context) and not any(_contains(context, a) for aliases in ALIASES.values() for a in aliases):
            section_kind = RequirementKind.PREFERRED
        elif len(context) < 100 and REQUIRED_MARKERS.search(context) and not any(_contains(context, a) for aliases in ALIASES.values() for a in aliases):
            section_kind = RequirementKind.REQUIRED
        elif len(context) < 100 and re.search(r"\b(responsibilities|what you will do|about the role)\b", context, re.I):
            section_kind = RequirementKind.UNSPECIFIED
        explicit_kind = RequirementKind.PREFERRED if PREFERRED_MARKERS.search(context) else (
            RequirementKind.REQUIRED if REQUIRED_MARKERS.search(context) else section_kind
        )
        kind = explicit_kind
        for canonical, aliases in ALIASES.items():
            if any(_contains(context, alias) for alias in aliases):
                previous = found.get(canonical)
                if previous is None or priority[kind] > priority[previous.kind]:
                    found[canonical] = JobRequirement(name=canonical, normalized_name=canonical, kind=kind, source_text=context)
    return list(found.values())
