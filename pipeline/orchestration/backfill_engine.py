"""
DE-011: Airflow Backfill Engine — Historical Backfill with Zero Duplicate State.

Provides automated historical backfill capabilities with deduplication
to ensure zero duplicate state during backfill operations.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from pipeline.orchestration.airflow_compat import DAG, PythonOperator
from pipeline.config import PipelineConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BackfillWindow:
    """Immutable backfill window specification."""
    start_date: datetime
    end_date: datetime
    window_id: str = field(init=False)

    def __post_init__(self):
        object.__setattr__(
            self,
            "window_id",
            f"backfill_{self.start_date.strftime('%Y%m%d')}_{self.end_date.strftime('%Y%m%d')}"
        )


@dataclass
class BackfillState:
    """Tracks backfill progress and deduplication state."""
    completed_windows: Set[str] = field(default_factory=set)
    failed_windows: Dict[str, str] = field(default_factory=dict)  # window_id -> error
    total_records_processed: int = 0
    total_duplicates_skipped: int = 0
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_completed(self, window_id: str) -> bool:
        return window_id in self.completed_windows

    def mark_completed(self, window_id: str, records_processed: int = 0) -> None:
        self.completed_windows.add(window_id)
        self.total_records_processed += records_processed
        self.last_updated = datetime.now(timezone.utc)

    def mark_failed(self, window_id: str, error: str) -> None:
        self.failed_windows[window_id] = error
        self.last_updated = datetime.now(timezone.utc)

    def to_json(self) -> str:
        return json.dumps({
            "completed_windows": list(self.completed_windows),
            "failed_windows": self.failed_windows,
            "total_records_processed": self.total_records_processed,
            "total_duplicates_skipped": self.total_duplicates_skipped,
            "last_updated": self.last_updated.isoformat(),
        })

    @classmethod
    def from_json(cls, json_str: str) -> "BackfillState":
        data = json.loads(json_str)
        state = cls()
        state.completed_windows = set(data.get("completed_windows", []))
        state.failed_windows = data.get("failed_windows", {})
        state.total_records_processed = data.get("total_records_processed", 0)
        state.total_duplicates_skipped = data.get("total_duplicates_skipped", 0)
        state.last_updated = datetime.fromisoformat(data["last_updated"])
        return state


class BackfillEngine:
    """
    Historical backfill engine with deduplication support.

    Features:
    - Configurable date range partitioning into windows
    - Deduplication via window-level completion tracking
    - Idempotent re-runs (skip already completed windows)
    - Checkpoint/resume capability
    - Progress tracking and reporting
    """

    def __init__(
        self,
        dag: DAG,
        window_size: timedelta = timedelta(days=1),
        state_file: Optional[Path] = None,
        max_parallel_windows: int = 1,
    ) -> None:
        self.dag = dag
        self.window_size = window_size
        self.state_file = state_file
        self.max_parallel_windows = max_parallel_windows
        self.state = BackfillState()

        if state_file and state_file.exists():
            self._load_state()

    def _load_state(self) -> None:
        """Load backfill state from checkpoint file."""
        try:
            with open(self.state_file, "r") as f:
                self.state = BackfillState.from_json(f.read())
            logger.info("Loaded backfill state: %d completed, %d failed",
                       len(self.state.completed_windows), len(self.state.failed_windows))
        except Exception as e:
            logger.warning("Failed to load backfill state: %s", e)

    def _save_state(self) -> None:
        """Save backfill state to checkpoint file."""
        if self.state_file:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_file, "w") as f:
                f.write(self.state.to_json())

    def generate_windows(self, start_date: datetime, end_date: datetime) -> List[BackfillWindow]:
        """Generate backfill windows from start to end date."""
        windows = []
        current = start_date
        while current < end_date:
            window_end = min(current + self.window_size, end_date)
            windows.append(BackfillWindow(start_date=current, end_date=window_end))
            current = window_end
        return windows

    def execute_backfill(
        self,
        start_date: datetime,
        end_date: datetime,
        task_callable: Callable[[datetime, datetime], Dict[str, Any]],
        task_prefix: str = "backfill",
    ) -> Dict[str, Any]:
        """
        Execute historical backfill over date range.

        Args:
            start_date: Start of backfill range (inclusive)
            end_date: End of backfill range (exclusive)
            task_callable: Callable that processes a window (start, end) -> result dict
            task_prefix: Prefix for generated task IDs

        Returns:
            Dict with execution summary
        """
        windows = self.generate_windows(start_date, end_date)
        logger.info("Starting backfill: %d windows from %s to %s",
                   len(windows), start_date.date(), end_date.date())

        results = {
            "total_windows": len(windows),
            "completed": 0,
            "skipped": 0,
            "failed": 0,
            "total_records": 0,
            "duplicates_skipped": 0,
            "errors": [],
        }

        for i, window in enumerate(windows):
            window_id = window.window_id

            # Skip if already completed
            if self.state.is_completed(window_id):
                logger.info("Skipping completed window: %s", window_id)
                results["skipped"] += 1
                continue

            # Check if previously failed and we should retry
            if window_id in self.state.failed_windows:
                logger.info("Retrying failed window: %s", window_id)

            logger.info("Processing window %d/%d: %s (%s to %s)",
                       i + 1, len(windows), window_id,
                       window.start_date.date(), window.end_date.date())

            try:
                # Execute the window task
                result = task_callable(window.start_date, window.end_date)

                # Record completion
                records = result.get("records_processed", 0)
                duplicates = result.get("duplicates_skipped", 0)

                self.state.mark_completed(window_id, records)
                self.state.total_duplicates_skipped += duplicates
                self._save_state()

                results["completed"] += 1
                results["total_records"] += records
                results["duplicates_skipped"] += duplicates

                logger.info("Window %s completed: %d records, %d duplicates skipped",
                           window_id, records, duplicates)

            except Exception as e:
                error_msg = str(e)
                self.state.mark_failed(window_id, error_msg)
                self._save_state()

                results["failed"] += 1
                results["errors"].append({"window": window_id, "error": error_msg})

                logger.error("Window %s failed: %s", window_id, error_msg)

                # Continue with next window (don't stop on single failure)
                continue

        logger.info("Backfill complete: %d completed, %d skipped, %d failed",
                   results["completed"], results["skipped"], results["failed"])
        return results


def create_backfill_tasks(
    dag: DAG,
    backfill_engine: BackfillEngine,
    start_date: datetime,
    end_date: datetime,
    task_callable: Callable[[datetime, datetime], Dict[str, Any]],
    task_prefix: str = "backfill",
) -> List[PythonOperator]:
    """
    Create Airflow tasks for each backfill window.

    Returns list of PythonOperator tasks that can be added to a DAG.
    """
    windows = backfill_engine.generate_windows(start_date, end_date)
    tasks = []

    for i, window in enumerate(windows):
        window_id = window.window_id

        def make_task_callable(w=window):
            def execute_window(**context):
                # Check if already completed
                if backfill_engine.state.is_completed(w.window_id):
                    logger.info("Skipping completed window: %s", w.window_id)
                    return {"status": "skipped", "reason": "already_completed"}

                # Execute the window
                result = task_callable(w.start_date, w.end_date)

                # Mark as completed
                records = result.get("records_processed", 0)
                duplicates = result.get("duplicates_skipped", 0)
                backfill_engine.state.mark_completed(w.window_id, records)
                backfill_engine._save_state()

                return result
            return execute_window

        task = PythonOperator(
            task_id=f"{task_prefix}_{window_id}",
            python_callable=make_task_callable(),
            retries=3,
            retry_delay=timedelta(seconds=30),
            retry_exponential_backoff=True,
            sla=timedelta(minutes=30),
            execution_timeout=timedelta(hours=2),
        )

        tasks.append(task)

    return tasks


def create_backfill_dag(
    dag_id: str,
    start_date: datetime,
    end_date: datetime,
    task_callable: Callable[[datetime, datetime], Dict[str, Any]],
    window_size: timedelta = timedelta(days=1),
    schedule_interval: Optional[str] = None,
    **dag_kwargs,
) -> DAG:
    """
    Factory function to create a complete backfill DAG with deduplication.

    Usage:
        def my_backfill_task(start, end):
            # Process data for date range
            return {"records_processed": 100}

        dag = create_backfill_dag(
            dag_id="my_backfill_dag",
            start_date=datetime(2026, 1, 1),
            end_date=datetime(2026, 12, 31),
            task_callable=my_backfill_task,
            window_size=timedelta(days=7),  # weekly windows
        )
    """
    dag = DAG(
        dag_id=dag_id,
        description=f"Backfill DAG for {dag_id} - historical backfill with deduplication",
        schedule_interval=schedule_interval,
        start_date=start_date,
        catchup=False,
        max_active_runs=1,
        tags=["backfill", "historical"],
        **dag_kwargs,
    )

    # Create backfill engine with state persistence
    state_file = Path("data/backfill_state") / f"{dag_id}_state.json"
    engine = BackfillEngine(
        dag=dag,
        window_size=window_size,
        state_file=state_file,
    )

    # Create backfill tasks
    tasks = create_backfill_tasks(dag, engine, start_date, end_date)

    # Chain tasks sequentially for ordering (or parallel if max_parallel > 1)
    for i in range(len(tasks) - 1):
        tasks[i] >> tasks[i + 1]

    return dag