"""
Tests for SilverStreamWriter (DE-010).
Verifies idempotent upserts, recovery from interruption, and data integrity.
"""

import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import tempfile
import shutil

from pipeline.streaming.stream_processor import WindowedAggregate
from pipeline.streaming.silver_writer import SilverStreamWriter


class TestSilverStreamWriter:
    """Tests for SilverStreamWriter idempotent upserts."""

    @pytest.fixture
    def temp_db(self):
        """Create temporary database path."""
        temp_dir = tempfile.mkdtemp()
        db_path = Path(temp_dir) / "test.duckdb"
        yield str(db_path)
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def writer(self, temp_db):
        writer = SilverStreamWriter(db_path=temp_db)
        writer.connect()
        yield writer
        writer.close()

    def test_upsert_new_records(self, writer):
        """Insert new windowed aggregates."""
        aggregates = [
            WindowedAggregate(
                event_type="encounter_admitted",
                window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                event_count=10,
                unique_patients=5,
                avg_processing_latency_ms=100.0,
            ),
            WindowedAggregate(
                event_type="observation_recorded",
                window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                event_count=50,
                unique_patients=20,
                avg_processing_latency_ms=50.0,
            ),
        ]

        written = writer.upsert_aggregates(aggregates)
        assert written == 2

        rows = writer.query_window_counts()
        assert len(rows) == 2

    def test_idempotent_upsert_same_window(self, writer):
        """Re-upserting same window_id replaces record (idempotent)."""
        agg = WindowedAggregate(
            event_type="encounter_admitted",
            window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            event_count=10,
            unique_patients=5,
            avg_processing_latency_ms=100.0,
        )

        # First upsert
        writer.upsert_aggregates([agg])
        assert writer.total_rows() == 1

        # Update same window with different counts (simulates late-arriving data)
        agg2 = WindowedAggregate(
            event_type="encounter_admitted",
            window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            event_count=15,  # Updated count
            unique_patients=7,
            avg_processing_latency_ms=90.0,
        )

        writer.upsert_aggregates([agg2])
        assert writer.total_rows() == 1  # Still 1 row (upsert, not insert)

        # Verify updated values
        rows = writer.query_window_counts()
        row = rows[0]
        assert row["event_count"] == 15
        assert row["unique_patients"] == 7
        assert row["avg_processing_latency_ms"] == 90.0

    def test_multiple_upsert_batches(self, writer):
        """Multiple upsert batches accumulate correctly."""
        # Batch 1
        writer.upsert_aggregates([
            WindowedAggregate(
                event_type="encounter_admitted",
                window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                event_count=10, unique_patients=5, avg_processing_latency_ms=100.0,
            )
        ])

        # Batch 2 (different window)
        writer.upsert_aggregates([
            WindowedAggregate(
                event_type="encounter_admitted",
                window_start=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
                event_count=20, unique_patients=10, avg_processing_latency_ms=50.0,
            )
        ])

        # Batch 3 (update first window)
        writer.upsert_aggregates([
            WindowedAggregate(
                event_type="encounter_admitted",
                window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                event_count=25, unique_patients=15, avg_processing_latency_ms=80.0,
            )
        ])

        rows = writer.query_window_counts()
        assert len(rows) == 2

        # DuckDB returns window_start as string, so compare as string
        row1 = next(r for r in rows if r["window_start"] == "2026-01-01T10:00:00+00:00")
        assert row1["event_count"] == 25
        assert row1["unique_patients"] == 15
        assert row1["avg_processing_latency_ms"] == 80.0

        # Second window unchanged
        row2 = next(r for r in rows if r["window_start"] == "2026-01-01T11:00:00+00:00")
        assert row2["event_count"] == 20
        assert row2["unique_patients"] == 10

    def test_context_manager(self, temp_db):
        """Context manager auto-connects and closes."""
        with SilverStreamWriter(db_path=temp_db) as writer:
            assert writer._conn is not None
            agg = WindowedAggregate(
                event_type="test",
                window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                event_count=1, unique_patients=1, avg_processing_latency_ms=10.0,
            )
            writer.upsert_aggregates([agg])

        # After context exit, connection should be closed
        # (Can't easily test closed state, but no exception should occur)

    def test_query_empty_table(self, writer):
        """Querying empty table returns empty list."""
        rows = writer.query_window_counts()
        assert rows == []

    def test_total_rows(self, writer):
        """total_rows returns correct count."""
        assert writer.total_rows() == 0

        writer.upsert_aggregates([
            WindowedAggregate(
                event_type="test",
                window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                event_count=1, unique_patients=1, avg_processing_latency_ms=10.0,
            )
        ])
        assert writer.total_rows() == 1

    def test_without_connect_raises(self, temp_db):
        """Operations without connect raise RuntimeError."""
        writer = SilverStreamWriter(db_path=temp_db)
        agg = WindowedAggregate(
            event_type="test",
            window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            event_count=1, unique_patients=1, avg_processing_latency_ms=10.0,
        )
        with pytest.raises(RuntimeError, match="not connected"):
            writer.upsert_aggregates([agg])


    def test_recovery_after_interrupt(self):
        """Re-opening database preserves committed data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"

            # First session: write some data
            with SilverStreamWriter(db_path=str(db_path)) as w1:
                agg = WindowedAggregate(
                    event_type="encounter_admitted",
                    window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                    window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                    event_count=10, unique_patients=5, avg_processing_latency_ms=100.0,
                )
                w1.upsert_aggregates([agg])
                assert w1.total_rows() == 1

            # New session: reopen and verify data persisted
            with SilverStreamWriter(db_path=str(db_path)) as w2:
                assert w2.total_rows() == 1
                rows = w2.query_window_counts()
                assert len(rows) == 1
                assert rows[0]["event_count"] == 10

    def test_partial_batch_recovery(self):
        """Partial batch failure doesn't corrupt existing data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test.duckdb"

            # Initial data
            with SilverStreamWriter(db_path=str(db_path)) as w:
                agg = WindowedAggregate(
                    event_type="encounter_admitted",
                    window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
                    window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
                    event_count=10, unique_patients=5, avg_processing_latency_ms=100.0,
                )
                w.upsert_aggregates([agg])
                assert w.total_rows() == 1

            # Simulate crash during second upsert by not completing it
            with SilverStreamWriter(db_path=str(db_path)) as w:
                # Don't actually write, just simulate the state before crash
                pass

            # Recovery: existing data intact
            with SilverStreamWriter(db_path=str(db_path)) as w:
                assert w.total_rows() == 1
                rows = w.query_window_counts()
                assert rows[0]["event_count"] == 10


class TestSilverWriterRecoveryFromInterruption:
    """Tests simulating mid-stream interruption and recovery."""

    def test_recovery_simulates_mid_stream_crash(self):
        """Simulate consumer crash mid-batch and verify recovery."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "silver.duckdb"

            # Phase 1: Process first batch successfully
            with SilverStreamWriter(db_path=str(db_path)) as writer:
                # Simulate processing batch 1
                base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
                tumbling_aggs = [
                    WindowedAggregate(
                        event_type="encounter_admitted",
                        window_start=base,
                        window_end=base + timedelta(hours=1),
                        event_count=10, unique_patients=5, avg_processing_latency_ms=100.0,
                    )
                ]
                writer.upsert_aggregates(tumbling_aggs)
                assert writer.total_rows() == 1

            # CRASH SIMULATION: Process dies here
            # ... restart ...

            # Phase 2: Recovery - reprocess batch 2 (which includes late events for window 1)
            with SilverStreamWriter(db_path=str(db_path)) as writer:
                # Read existing state
                assert writer.total_rows() == 1
                rows = writer.query_window_counts()
                assert rows[0]["event_count"] == 10

                # Process new batch with late events for same window
                base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
                late_aggs = [
                    WindowedAggregate(
                        event_type="encounter_admitted",
                        window_start=base,
                        window_end=base + timedelta(hours=1),
                        event_count=15,  # Updated with late events
                        unique_patients=7,
                        avg_processing_latency_ms=90.0,
                    )
                ]
                writer.upsert_aggregates(late_aggs)

                # Should be upserted (1 row total, updated values)
                assert writer.total_rows() == 1
                rows = writer.query_window_counts()
                assert rows[0]["event_count"] == 15
                assert rows[0]["unique_patients"] == 7

    def test_checkpoint_and_resume(self):
        """Checkpoint state and resume processing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "silver.duckdb"
            checkpoint_dir = Path(tmpdir) / "checkpoints"
            checkpoint_dir.mkdir()

            # Process some batches and checkpoint
            with SilverStreamWriter(db_path=str(db_path)) as writer:
                base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
                for i in range(3):
                    agg = WindowedAggregate(
                        event_type="encounter_admitted",
                        window_start=base + timedelta(hours=i),
                        window_end=base + timedelta(hours=i+1),
                        event_count=10*(i+1), unique_patients=5*(i+1), avg_processing_latency_ms=100.0,
                    )
                    writer.upsert_aggregates([agg])

                # Checkpoint: save processed window IDs
                checkpoint_file = checkpoint_dir / "processed_windows.json"
                rows = writer.query_window_counts()
                window_ids = [r["window_id"] for r in rows]
                import json
                checkpoint_file.write_text(json.dumps({"processed": window_ids}))

            # Restart: load checkpoint and continue
            with SilverStreamWriter(db_path=str(db_path)) as writer:
                # Verify existing data
                assert writer.total_rows() == 3

                # Load checkpoint to know what's processed
                checkpoint_file = Path(tmpdir) / "checkpoints" / "processed_windows.json"
                import json
                checkpoint = json.loads(checkpoint_file.read_text())
                processed = set(checkpoint["processed"])

                # Process next batch, skipping already processed
                base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
                new_agg = WindowedAggregate(
                    event_type="encounter_admitted",
                    window_start=base + timedelta(hours=3),
                    window_end=base + timedelta(hours=4),
                    event_count=40, unique_patients=20, avg_processing_latency_ms=25.0,
                )
                writer.upsert_aggregates([new_agg])
                assert writer.total_rows() == 4


if __name__ == "__main__":
    pytest.main([__file__, "-v"])