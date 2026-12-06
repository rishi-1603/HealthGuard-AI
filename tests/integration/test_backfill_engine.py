"""
Tests for Backfill Engine (DE-011).
Verifies backfill window generation, deduplication, checkpoint/resume.
"""

import json
import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import shutil

from pipeline.orchestration.backfill_engine import (
    BackfillEngine,
    BackfillWindow,
    BackfillState,
    create_backfill_tasks,
)


class TestBackfillWindow:
    """Tests for BackfillWindow generation."""

    def test_window_id_generation(self):
        """Window ID is deterministic from dates."""
        w1 = BackfillWindow(
            start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2026, 1, 8, tzinfo=timezone.utc),
        )
        w2 = BackfillWindow(
            start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2026, 1, 8, tzinfo=timezone.utc),
        )
        assert w1.window_id == w2.window_id

    def test_different_dates_different_ids(self):
        """Different dates produce different window IDs."""
        w1 = BackfillWindow(
            start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_date=datetime(2026, 1, 8, tzinfo=timezone.utc),
        )
        w2 = BackfillWindow(
            start_date=datetime(2026, 1, 8, tzinfo=timezone.utc),
            end_date=datetime(2026, 1, 15, tzinfo=timezone.utc),
        )
        assert w1.window_id != w2.window_id


class TestBackfillState:
    """Tests for BackfillState management."""

    def test_mark_completed(self):
        """Mark window as completed updates state."""
        state = BackfillState()
        window_id = "backfill_20260101_20260108"

        state.mark_completed("window_1", 100)

        assert state.is_completed("window_1")
        assert state.total_records_processed == 100
        assert state.total_duplicates_skipped == 0

    def test_mark_failed(self):
        """Mark window as failed records error."""
        state = BackfillState()
        state.mark_failed("window_1", "Connection timeout")

        assert "window_1" in state.failed_windows
        assert state.failed_windows["window_1"] == "Connection timeout"

    def test_duplicate_detection(self):
        """Completed windows are detected as already processed."""
        state = BackfillState()
        state.mark_completed("window_1")

        assert state.is_completed("window_1")

    def test_json_serialization(self):
        """State serializes to/from JSON correctly."""
        state = BackfillState()
        state.mark_completed("window_1", 100)
        state.total_duplicates_skipped = 5
        state.mark_failed("window_2", "Error")

        json_str = state.to_json()
        restored = BackfillState.from_json(json_str)

        assert restored.is_completed("window_1")
        assert restored.total_records_processed == 100
        assert restored.total_duplicates_skipped == 5
        assert restored.failed_windows["window_2"] == "Error"

    def test_last_updated_timestamp(self):
        """Last updated timestamp is tracked."""
        state = BackfillState()
        state.mark_completed("window_1")

        assert state.last_updated is not None
        assert isinstance(state.last_updated, datetime)


class TestBackfillEngine:
    """Tests for BackfillEngine core functionality."""

    @pytest.fixture
    def temp_state_file(self):
        """Create temporary state file."""
        temp_dir = tempfile.mkdtemp()
        state_file = Path(temp_dir) / "backfill_state.json"
        yield Path(state_file)
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def engine(self, temp_state_file):
        from pipeline.orchestration.airflow_compat import DAG
        dag = DAG(dag_id="test_dag")
        return BackfillEngine(dag=dag, window_size=timedelta(days=7), state_file=temp_state_file)

    def test_generate_windows(self, engine):
        """Generate backfill windows from start to end date."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 31, tzinfo=timezone.utc)

        windows = engine.generate_windows(start, end)

        # Should generate 5 windows (Jan 1-7, 8-14, 15-21, 22-28, 29-31)
        assert len(windows) == 5
        assert windows[0].start_date == datetime(2026, 1, 1, tzinfo=timezone.utc)
        assert windows[0].end_date == datetime(2026, 1, 8, tzinfo=timezone.utc)
        assert windows[-1].end_date == datetime(2026, 1, 31, tzinfo=timezone.utc)

    def test_window_id_deterministic(self, engine):
        """Window IDs are deterministic."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 8, tzinfo=timezone.utc)

        w1 = BackfillWindow(start_date=start, end_date=end)
        w2 = BackfillWindow(start_date=start, end_date=end)

        assert w1.window_id == w2.window_id

    def test_execute_backfill_skips_completed(self, engine):
        """Backfill skips already completed windows."""
        # Pre-mark one window as completed
        window_id = "backfill_20260101_20260108"
        engine.state.mark_completed(window_id)

        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 8, tzinfo=timezone.utc)

        def mock_task(start_date, end_date):
            return {"records_processed": 100}

        results = engine.execute_backfill(start, end, mock_task)

        # Should skip the pre-completed window
        assert results["skipped"] >= 1

    def test_execute_backfill_records_results(self, engine):
        """Backfill records processing results correctly."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 15, tzinfo=timezone.utc)  # 2 weeks = 2 windows

        def mock_task(start_date, end_date):
            return {"records_processed": 50, "duplicates_skipped": 5}

        results = engine.execute_backfill(
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 1, 15, tzinfo=timezone.utc),
            mock_task,
        )

        assert results["completed"] == 2
        assert results["total_records"] == 100
        assert results["duplicates_skipped"] == 10

    def test_execute_backfill_handles_errors(self, engine):
        """Backfill handles task errors gracefully."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 15, tzinfo=timezone.utc)

        call_count = [0]

        def failing_task(start_date, end_date):
            call_count[0] += 1
            if call_count[0] == 1:
                raise ValueError("Simulated failure")
            return {"records_processed": 10}

        results = engine.execute_backfill(
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 1, 15, tzinfo=timezone.utc),
            failing_task,
        )

        # Should continue after failure
        assert results["failed"] >= 1
        assert results["completed"] >= 1
        assert len(results["errors"]) >= 1

    def test_checkpoint_resume(self, engine, temp_state_file):
        """Backfill state persists across engine restarts."""
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 15, tzinfo=timezone.utc)

        def mock_task(start_date, end_date):
            return {"records_processed": 10}

        # First run
        engine.execute_backfill(start, end, mock_task)

        # Create new engine with same state file
        from pipeline.orchestration.airflow_compat import DAG
        dag2 = DAG(dag_id="test_dag2")
        engine2 = BackfillEngine(dag=dag2, window_size=timedelta(days=7), state_file=temp_state_file)

        # Should have loaded previous state
        assert len(engine2.state.completed_windows) >= 1

    def test_state_persistence(self, engine, temp_state_file):
        """State saves to and loads from file."""
        engine.state.mark_completed("test_window", 100)
        engine._save_state()

        # Create new engine with same state file
        from pipeline.orchestration.airflow_compat import DAG
        dag2 = DAG(dag_id="test_dag2")
        engine2 = BackfillEngine(dag=dag2, state_file=temp_state_file)

        assert engine2.state.is_completed("test_window")
        assert engine2.state.total_records_processed == 100


class TestBackfillTaskCreation:
    """Tests for Airflow task creation from backfill engine."""

    def test_create_backfill_tasks(self):
        """Create Airflow tasks from backfill windows."""
        from pipeline.orchestration.airflow_compat import DAG
        from pipeline.orchestration.backfill_engine import create_backfill_tasks

        dag = DAG(dag_id="test_dag")
        engine = BackfillEngine(dag=dag, window_size=timedelta(days=7))

        def mock_task(start_date, end_date):
            return {"records_processed": 10}

        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 1, 15, tzinfo=timezone.utc)  # 2 windows

        tasks = create_backfill_tasks(dag, engine, start, end, mock_task, "test")

        assert len(tasks) == 2
        for task in tasks:
            assert task.task_id.startswith("test_backfill_")
            assert task.retries == 3
            assert task.retry_exponential_backoff is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])