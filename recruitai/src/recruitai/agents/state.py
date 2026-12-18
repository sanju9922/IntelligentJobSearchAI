"""Minimal checkpoint-safe state: IDs and search parameters, never resume text."""

from typing import TypedDict


class CandidateDiscoveryState(TypedDict, total=False):
    execution_id: str
    candidate_id: str
    query: dict
    profile_ready: bool
    job_ids: list[str]
    matched_job_ids: list[str]
    errors: list[dict[str, str]]
    status: str


class WorkflowSummary(TypedDict):
    execution_id: str
    status: str
    job_ids: list[str]
    matched_job_ids: list[str]
    errors: list[dict[str, str]]
