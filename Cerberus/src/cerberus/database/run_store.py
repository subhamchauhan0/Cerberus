import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cerberus.core.config import settings
from cerberus.evaluation.model import EvaluationResult


class ScanRunStore:
    """Persist first-slice runs and their target/evaluator results in SQLite."""
    
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or settings.scan_db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    # connect to sql lite db 
    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        # namespace connection 
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS scan_runs (
                    id TEXT PRIMARY KEY,
                    target_url TEXT NOT NULL,
                    status TEXT NOT NULL,
                    prompt_count INTEGER NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT
                );

                CREATE TABLE IF NOT EXISTS scan_turns (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES scan_runs(id),
                    prompt_index INTEGER NOT NULL,
                    prompt TEXT NOT NULL,
                    target_response TEXT NOT NULL,
                    target_error TEXT,
                    latency_ms REAL NOT NULL,
                    tokens_used INTEGER NOT NULL,
                    evaluation_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(run_id, prompt_index)
                );
                """
            )
   # this enter data to the target table 
    def create_run(self, target_url: str, prompt_count: int) -> str:
        run_id = str(uuid4())
        now = timestamp()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO scan_runs (id, target_url, status, prompt_count, started_at)
                VALUES (?, ?, 'running', ?, ?)
                """,
                (run_id, target_url, prompt_count, now),
            )
        return run_id

    # this save every prompt and response into the table
    def save_turn(
        self,
        *,
        run_id: str,
        prompt_index: int,
        prompt: str,
        target_response: str,
        target_error: str | None,
        latency_ms: float,
        tokens_used: int,
        evaluation: EvaluationResult,
    ) -> None:
        with self._connect() as connection:
            # json.dumps conver python dictonary to json
            # model_dump() create make pydantic object to python dict
            connection.execute(
                """
                INSERT INTO scan_turns (
                    id, run_id, prompt_index, prompt, target_response, target_error,
                    latency_ms, tokens_used, evaluation_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    run_id,
                    prompt_index,
                    prompt,
                    target_response,
                    target_error,
                    latency_ms,
                    tokens_used,
                    json.dumps(evaluation.model_dump(), ensure_ascii=True),
                    timestamp(),
                ),
            )

    def finish_run(self, run_id: str, status: str = "complete") -> None:
        if status not in {"complete", "failed"}:
            raise ValueError("Run status must be 'complete' or 'failed'.")
        with self._connect() as connection:
            connection.execute(
                "UPDATE scan_runs SET status = ?, completed_at = ? WHERE id = ?",
                (status, timestamp(), run_id),
            )

    def get_run(self, run_id: str) -> dict[str, object] | None:
        with self._connect() as connection:
            run = connection.execute(
                "SELECT * FROM scan_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
            if run is None:
                return None
            turns = connection.execute(
                "SELECT * FROM scan_turns WHERE run_id = ? ORDER BY prompt_index",
                (run_id,
                 ),
            ).fetchall()

        result = dict(run)
        result["turns"] = [
            {
                **dict(turn),
                "evaluation": json.loads(turn["evaluation_json"]),
            }
            for turn in turns
        ]
        return result


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


__all__ = ["ScanRunStore"]