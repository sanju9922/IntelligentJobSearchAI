"""Checkpointed, resumable candidate discovery and ranking workflow."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.sqlite import SqliteSaver

from src.recruitai.agents.state import CandidateDiscoveryState, WorkflowSummary
from src.recruitai.candidate.repository import CandidateRepository
from src.recruitai.discovery.models import JobRecord
from src.recruitai.discovery.repository import JobRepository
from src.recruitai.discovery.service import DiscoveryService
from src.recruitai.discovery.sources.base import DiscoveryQuery
from src.recruitai.infrastructure.database.connection import Database
from src.recruitai.matching.ranking import rank_job
from src.recruitai.matching.repository import MatchRepository
from src.recruitai.shared.enums import WorkflowStatus
from src.recruitai.shared.exceptions import NotFound, ValidationFailure

logger = logging.getLogger(__name__)


class CandidateDiscoveryWorkflow:
    def __init__(
        self,
        database: Database,
        candidate_repository: CandidateRepository,
        discovery_service: DiscoveryService,
        job_repository: JobRepository,
        match_repository: MatchRepository,
        checkpoint_path: Path | None = None,
    ) -> None:
        self.database = database
        self.candidates = candidate_repository
        self.discovery = discovery_service
        self.jobs = job_repository
        self.matches = match_repository
        self.checkpoint_path = checkpoint_path or database.path.with_name("workflow-checkpoints.sqlite3")
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

    def run(self, candidate_id: str, query: DiscoveryQuery, execution_id: str | None = None) -> WorkflowSummary:
        run_id = execution_id or str(uuid4())
        query_state = asdict(query)
        input_hash = hashlib.sha256(json.dumps({"candidate": candidate_id, "query": query_state}, sort_keys=True).encode()).hexdigest()
        existing = self.database.execute("SELECT input_hash,status,state_json FROM workflow_executions WHERE id=?", (run_id,)).fetchone()
        if existing and existing["input_hash"] != input_hash:
            raise ValidationFailure("Workflow ID already belongs to different input")
        if existing and existing["status"] == WorkflowStatus.COMPLETED.value:
            return WorkflowSummary(**json.loads(existing["state_json"]))
        if existing and existing["status"] == WorkflowStatus.PARTIAL.value:
            state_json = json.loads(existing["state_json"])
            job_ids = state_json.get("job_ids", [])
            if job_ids:
                return self._retry_pending(run_id, input_hash, candidate_id, query_state, state_json)
        now = datetime.now(UTC).isoformat()
        self.database.execute(
            "INSERT INTO workflow_executions(id,workflow_type,status,input_hash,state_json,started_at,updated_at) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET status='RUNNING',error_text=NULL,updated_at=excluded.updated_at",
            (run_id, "candidate_discovery", WorkflowStatus.RUNNING.value, input_hash, "{}", now, now),
        )
        initial: CandidateDiscoveryState = {
            "execution_id": run_id, "candidate_id": candidate_id, "query": query_state,
            "profile_ready": False, "job_ids": [], "matched_job_ids": [], "errors": [], "status": "RUNNING",
        }
        try:
            with SqliteSaver.from_conn_string(str(self.checkpoint_path)) as checkpointer:
                checkpointer.setup()
                graph = self._build_graph().compile(checkpointer=checkpointer)
                state = graph.invoke(initial, {"configurable": {"thread_id": run_id}})
            return WorkflowSummary(
                execution_id=run_id, status=state["status"], job_ids=state["job_ids"],
                matched_job_ids=state["matched_job_ids"], errors=state["errors"],
            )
        except Exception as exc:
            self.database.execute(
                "UPDATE workflow_executions SET status=?,error_text=?,updated_at=? WHERE id=?",
                (WorkflowStatus.FAILED.value, type(exc).__name__, datetime.now(UTC).isoformat(), run_id),
            )
            logger.exception("Candidate workflow failed (execution_id=%s)", run_id)
            raise

    def _build_graph(self):
        builder = StateGraph(CandidateDiscoveryState)
        builder.add_node("load_profile", self._load_profile)
        builder.add_node("discover", self._discover)
        builder.add_node("rank", self._rank)
        builder.add_node("finalize", self._finalize)
        builder.add_edge(START, "load_profile")
        builder.add_conditional_edges("load_profile", lambda state: "discover" if state["profile_ready"] else "finalize")
        builder.add_conditional_edges("discover", lambda state: "rank" if state["job_ids"] else "finalize")
        builder.add_edge("rank", "finalize")
        builder.add_edge("finalize", END)
        return builder

    def _load_profile(self, state: CandidateDiscoveryState) -> dict:
        profile = self.candidates.get_profile(state["candidate_id"])
        if profile is None:
            errors = [*state.get("errors", []), {"stage": "profile", "error": "ProfileNotFound"}]
            result = {"profile_ready": False, "errors": errors}
        else:
            result = {"profile_ready": True}
        self._checkpoint(state, "load_profile", result)
        return result

    def _discover(self, state: CandidateDiscoveryState) -> dict:
        result = self.discovery.discover(DiscoveryQuery(**state["query"]))
        job_ids = []
        for job in result.jobs:
            row = self.database.execute(
                "SELECT job_id FROM job_sources WHERE source_url=? ORDER BY discovered_at DESC LIMIT 1",
                (str(job.source_url),),
            ).fetchone()
            if row and row[0] not in job_ids:
                job_ids.append(str(row[0]))
        errors = [*state.get("errors", []), *(
            {"stage": item.source_name, "board": item.board, "error": item.message.split(":", 1)[0]}
            for item in result.errors
        )]
        result_state = {"job_ids": job_ids, "errors": errors}
        self._checkpoint(state, "discover", result_state)
        return result_state

    def _rank(self, state: CandidateDiscoveryState) -> dict:
        profile = self.candidates.get_profile(state["candidate_id"])
        if profile is None:
            result = {"matched_job_ids": [], "errors": [*state.get("errors", []), {"stage": "rank", "error": "ProfileNotFound"}]}
        else:
            matched, errors = [], []
            for job_id in state.get("job_ids", []):
                row = self.database.execute(
                    "SELECT j.*, COALESCE((SELECT source_name FROM job_sources WHERE job_id=j.id ORDER BY discovered_at LIMIT 1),'unknown') AS source_name "
                    "FROM jobs j WHERE j.id=?", (job_id,),
                ).fetchone()
                if not row:
                    errors.append({"stage": "rank", "job_id": job_id, "error": "JobNotFound"})
                    continue
                try:
                    job = JobRecord(
                        title=row["title"], company=row["company"], location=row["location"],
                        employment_type=row["employment_type"], seniority=row["seniority"], description=row["description"],
                        canonical_url=row["canonical_url"], source_url=row["canonical_url"], source_name=row["source_name"],
                    )
                    self.matches.save(profile.id, job_id, rank_job(profile, job))
                    matched.append(job_id)
                except Exception as exc:
                    errors.append({"stage": "rank", "job_id": job_id, "error": type(exc).__name__})
            result = {"matched_job_ids": matched, "errors": [*state.get("errors", []), *errors]}
        self._checkpoint(state, "rank", result)
        return result

    def _finalize(self, state: CandidateDiscoveryState) -> dict:
        errors = state.get("errors", [])
        status = WorkflowStatus.PARTIAL.value if errors else WorkflowStatus.COMPLETED.value
        summary = WorkflowSummary(
            execution_id=state["execution_id"], status=status,
            job_ids=state.get("job_ids", []), matched_job_ids=state.get("matched_job_ids", []), errors=errors,
        )
        payload = json.dumps({
            **summary,
            "candidate_id": state.get("candidate_id"),
            "query": state.get("query", {}),
        })
        self._checkpoint(state, "finalize", summary)
        self.database.execute(
            "UPDATE workflow_executions SET status=?,state_json=?,error_text=NULL,updated_at=?,completed_at=? WHERE id=?",
            (status, payload, datetime.now(UTC).isoformat(), datetime.now(UTC).isoformat(), state["execution_id"]),
        )
        return {"status": status}

    def _checkpoint(self, state: CandidateDiscoveryState, node_name: str, update: dict) -> None:
        safe_state = {
            "candidate_id": state.get("candidate_id"),
            "query": state.get("query", {}),
            "job_ids": update.get("job_ids", state.get("job_ids", [])),
            "matched_job_ids": update.get("matched_job_ids", state.get("matched_job_ids", [])),
            "errors": update.get("errors", state.get("errors", [])),
        }
        now = datetime.now(UTC).isoformat()
        with self.database.transaction() as connection:
            connection.execute(
                "INSERT INTO workflow_checkpoints(id,execution_id,node_name,state_json,created_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(execution_id,node_name) DO UPDATE SET state_json=excluded.state_json,created_at=excluded.created_at",
                (str(uuid4()), state["execution_id"], node_name, json.dumps(safe_state), now),
            )
            connection.execute("UPDATE workflow_executions SET state_json=?,updated_at=? WHERE id=?",
                               (json.dumps(safe_state), now, state["execution_id"]))

    def _retry_pending(self, run_id: str, input_hash: str, candidate_id: str, query: dict, prior: dict) -> WorkflowSummary:
        """Re-run idempotent discovery/ranking nodes for records that previously failed."""
        self.database.execute("UPDATE workflow_executions SET status='RUNNING',updated_at=? WHERE id=?", (datetime.now(UTC).isoformat(), run_id))
        state: CandidateDiscoveryState = {
            "execution_id": run_id, "candidate_id": candidate_id, "query": query,
            "profile_ready": True, "job_ids": prior.get("job_ids", []),
            "matched_job_ids": [], "errors": [], "status": "RUNNING",
        }
        try:
            with SqliteSaver.from_conn_string(str(self.checkpoint_path)) as checkpointer:
                checkpointer.setup()
                graph = self._build_graph().compile(checkpointer=checkpointer)
                state = graph.invoke(state, {"configurable": {"thread_id": run_id}})
            return WorkflowSummary(execution_id=run_id, status=state["status"], job_ids=state["job_ids"], matched_job_ids=state["matched_job_ids"], errors=state["errors"])
        except Exception as exc:
            self.database.execute("UPDATE workflow_executions SET status='FAILED',error_text=?,updated_at=? WHERE id=?", (type(exc).__name__, datetime.now(UTC).isoformat(), run_id))
            raise
