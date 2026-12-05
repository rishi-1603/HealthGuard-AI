"""
Tests for DuckDB Stream Processor (DE-010).
Verifies event-time windowing, watermarking, late event handling, and aggregation.
"""

import pytest
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any

from pipeline.streaming.stream_processor import (
    DuckDbStreamProcessor,
    WindowSpec,
    WindowedAggregate,
    WatermarkState,
)
from pipeline.streaming.models import ClinicalEvent, ClinicalEventType, generate_deterministic_event_id


class TestWatermarkState:
    """Tests for watermark tracking and late event detection."""

    def test_watermark_advances_with_max_timestamp(self):
        """Watermark advances to max timestamp minus delay."""
        ws = WatermarkState(delay_minutes=5)
        assert ws.watermark == datetime.min.replace(tzinfo=timezone.utc)

        ts1 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        ws.advance(ts1)
        assert ws.watermark == ts1 - timedelta(minutes=5)

        ts2 = datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc)
        ws.advance(ts2)
        assert ws.watermark == ts2 - timedelta(minutes=5)

    def test_late_detection_before_watermark(self):
        """Events before watermark are flagged as late."""
        ws = WatermarkState(delay_minutes=5)
        ts = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        ws.advance(ts)

        late_ts = datetime(2026, 1, 1, 9, 50, 0, tzinfo=timezone.utc)
        assert ws.is_late(late_ts)

        on_time_ts = datetime(2026, 1, 1, 10, 1, 0, tzinfo=timezone.utc)
        assert not ws.is_late(on_time_ts)

    def test_watermark_initial_state(self):
        """Initial watermark is minimum datetime."""
        ws = WatermarkState(delay_minutes=5)
        assert ws.watermark == datetime.min.replace(tzinfo=timezone.utc)
        assert not ws.is_late(datetime.now(timezone.utc))


class TestWindowSpec:
    """Tests for window specification."""

    def test_tumbling_window(self):
        """Tumbling window: slide equals size."""
        spec = WindowSpec(size_minutes=60, slide_minutes=60)
        assert spec.is_tumbling
        assert not spec.is_sliding

    def test_sliding_window(self):
        """Sliding window: slide less than size."""
        spec = WindowSpec(size_minutes=60, slide_minutes=15)
        assert spec.is_sliding
        assert not spec.is_tumbling

    def test_sliding_steps(self):
        """Sliding window steps = size / slide."""
        spec = WindowSpec(size_minutes=60, slide_minutes=15)
        assert spec.size_minutes // spec.slide_minutes == 4


class TestDuckDbStreamProcessor:
    """Tests for the core stream processor."""

    @pytest.fixture
    def processor(self):
        tumbling = WindowSpec(size_minutes=60, slide_minutes=60)
        sliding = WindowSpec(size_minutes=60, slide_minutes=15)
        return DuckDbStreamProcessor(
            tumbling_window=tumbling,
            sliding_window=sliding,
            watermark_delay_minutes=5,
        )

    def _make_event(self, event_type: str, patient_id: str, ts: datetime, **extra) -> Dict[str, Any]:
        """Helper to create a raw event dict."""
        return {
            "event_type": event_type,
            "patient_id": patient_id,
            "encounter_id": f"enc-{patient_id}",
            "event_timestamp": ts.isoformat(),
            "processing_latency_ms": 10.0,
            **extra,
        }

    def test_tumbling_window_accumulation(self, processor):
        """Events within same tumbling window are aggregated."""
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        events = [
            self._make_event("encounter_admitted", "p1", base + timedelta(minutes=5)),
            self._make_event("encounter_admitted", "p2", base + timedelta(minutes=30)),
            self._make_event("encounter_admitted", "p3", base + timedelta(minutes=55)),
        ]

        processor.process_events(events)
        tumbling = processor.flush_tumbling()

        # All 3 events in same 60-min window
        assert len(tumbling) == 1
        agg = tumbling[0]
        assert agg.event_type == "encounter_admitted"
        assert agg.event_count == 3
        assert agg.unique_patients == 3
        assert agg.window_start == datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        assert agg.window_end == datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc)

    def test_separate_tumbling_windows(self, processor):
        """Events in different tumbling windows are separated."""
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        events = [
            self._make_event("encounter_admitted", "p1", base + timedelta(minutes=30)),  # Window 10:00
            self._make_event("encounter_admitted", "p2", base + timedelta(hours=1, minutes=30)),  # Window 11:00
        ]

        processor.process_events(events)
        tumbling = processor.flush_tumbling()

        assert len(tumbling) == 2
        assert tumbling[0].window_start == base
        assert tumbling[1].window_start == base + timedelta(hours=1)

    def test_sliding_window_multiple_overlapping(self, processor):
        """Sliding window creates multiple overlapping windows per event."""
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        # Event at 10:30 with 60 min window, 15 min slide
        # Should appear in 4 windows: 9:45-10:45, 10:00-11:00, 10:15-11:15, 10:30-11:30
        ts = base + timedelta(minutes=30)
        event = {
            "event_type": "observation_recorded",
            "patient_id": "p1",
            "encounter_id": "enc-1",
            "event_timestamp": ts.isoformat(),
            "processing_latency_ms": 10.0,
        }

        processor.process_events([event])
        sliding = processor.flush_sliding()

        # Event at 10:30 belongs to 4 windows: 9:45, 10:00, 10:15, 10:30 starts
        relevant = [w for w in sliding if w.window_start <= datetime(2026, 1, 1, 10, 30, tzinfo=timezone.utc) < w.window_end]
        assert len(relevant) == 4  # 9:45, 10:00, 10:15, 10:30 windows

    def test_late_event_discarded(self, processor):
        """Events older than watermark are discarded."""
        # First batch: advance watermark to 10:00 - 5min = 9:55 (watermark delay = 5)
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        events = [
            {"event_type": "encounter_admitted", "patient_id": "p1", "encounter_id": "e1",
             "event_timestamp": base.isoformat(), "processing_latency_ms": 10}
        ]
        processor.process_events(events)  # Advances watermark to 10:00 - 5min = 9:55

        # Second batch: event at 9:40 (15 min before watermark of 9:55) should be late
        late_event = {
            "event_type": "encounter_admitted",
            "patient_id": "p2",
            "encounter_id": "e2",
            "event_timestamp": (base - timedelta(minutes=20)).isoformat(),
            "processing_latency_ms": 10,
        }
        processor.process_events([late_event])

        # Event should be discarded as late
        assert processor.discarded_late_count == 1

    def test_watermark_advances_across_batches(self, processor):
        """Watermark advances to batch maximum after each batch."""
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        # Batch 1: up to 10:30
        processor.process_events([
            self._make_event("encounter_admitted", "p1", base + timedelta(minutes=30))
        ])

        # Watermark should be around 10:30 - 5 min = 10:25
        wm1 = processor._watermark.watermark

        # Batch 2: up to 11:30
        processor.process_events([
            self._make_event("encounter_admitted", "p2", base + timedelta(hours=1, minutes=30))
        ])

        # Watermark should advance
        wm2 = processor._watermark.watermark
        assert wm2 > wm1

    def test_different_event_types_separate_windows(self, processor):
        """Different event types produce separate window aggregates."""
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        events = [
            self._make_event("encounter_admitted", "p1", base + timedelta(minutes=10)),
            self._make_event("observation_recorded", "p2", base + timedelta(minutes=20)),
        ]

        processor.process_events(events)
        tumbling = processor.flush_tumbling()

        assert len(tumbling) == 2
        types = {w.event_type for w in tumbling}
        assert "encounter_admitted" in types
        assert "observation_recorded" in types

    def test_avg_latency_calculation(self, processor):
        """Average latency is correctly computed."""
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        events = [
            {**self._make_event("encounter_admitted", "p1", base + timedelta(minutes=10)), "processing_latency_ms": 100.0},
            {**self._make_event("encounter_admitted", "p2", base + timedelta(minutes=20)), "processing_latency_ms": 200.0},
            {**self._make_event("encounter_admitted", "p3", base + timedelta(minutes=30)), "processing_latency_ms": 300.0},
        ]

        processor.process_events(events)
        tumbling = processor.flush_tumbling()

        assert len(tumbling) == 1
        assert tumbling[0].avg_processing_latency_ms == 200.0  # (100+200+300)/3


class TestWindowedAggregate:
    """Tests for WindowedAggregate model."""

    def test_window_id_deterministic(self):
        """Same window parameters produce same window_id."""
        w1 = WindowedAggregate(
            event_type="test",
            window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            event_count=10,
            unique_patients=5,
            avg_processing_latency_ms=100.0,
        )
        w2 = WindowedAggregate(
            event_type="test",
            window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            event_count=10,
            unique_patients=5,
            avg_processing_latency_ms=100.0,
        )
        assert w1.window_id == w2.window_id

    def test_window_id_changes_with_params(self):
        """Different window parameters produce different window_id."""
        w1 = WindowedAggregate(
            event_type="test",
            window_start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            event_count=10,
            unique_patients=5,
            avg_processing_latency_ms=100.0,
        )
        w2 = WindowedAggregate(
            event_type="test",
            window_start=datetime(2026, 1, 1, 11, 0, 0, tzinfo=timezone.utc),
            window_end=datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            event_count=10,
            unique_patients=5,
            avg_processing_latency_ms=100.0,
        )
        assert w1.window_id != w2.window_id


class TestProcessorRecovery:
    """Tests for processor state recovery after interruption."""

    def test_flush_then_resume(self):
        """Flushing and resuming processor preserves state."""
        tumbling = WindowSpec(size_minutes=60, slide_minutes=60)
        processor = DuckDbStreamProcessor(tumbling_window=tumbling, watermark_delay_minutes=5)

        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        processor.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p1", "encounter_id": "e1",
             "event_timestamp": (base + timedelta(minutes=10)).isoformat(), "processing_latency_ms": 10}
        ])

        # Flush and get aggregates
        agg1 = processor.flush_tumbling()
        assert len(agg1) == 1

        # Resume processing (simulate consumer restart)
        processor2 = DuckDbStreamProcessor(tumbling_window=WindowSpec(size_minutes=60, slide_minutes=60), watermark_delay_minutes=5)
        # Simulate same state by processing same events again
        processor2.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p1", "encounter_id": "e1",
             "event_timestamp": (datetime(2026, 1, 1, 10, 10, 0, tzinfo=timezone.utc)).isoformat(), "processing_latency_ms": 10}
        ])

        # Should be able to process without error
        agg2 = processor2.flush_tumbling()
        assert len(agg2) == 1

    def test_checkpoint_watermark(self):
        """Watermark state can be checkpointed and restored."""
        processor = DuckDbStreamProcessor(watermark_delay_minutes=5)

        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        processor.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p1", "encounter_id": "e1",
             "event_timestamp": (base + timedelta(minutes=30)).isoformat(), "processing_latency_ms": 10}
        ])

        # Capture watermark state
        wm = processor._watermark.watermark

        # Create new processor and restore watermark
        processor2 = DuckDbStreamProcessor(watermark_delay_minutes=5)
        processor2._watermark._max_ts = processor._watermark._max_ts

        # Should have same watermark
        assert processor2._watermark.watermark == wm


class TestLateEventHandling:
    """Tests for late-arriving event reconciliation."""

    def test_late_event_within_watermark_accepted(self):
        """Events within watermark delay are accepted."""
        processor = DuckDbStreamProcessor(watermark_delay_minutes=10)
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        # First batch: event at 10:30 advances watermark to 10:30 - 10min = 10:20
        processor.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p1", "encounter_id": "e1",
             "event_timestamp": (base + timedelta(minutes=30)).isoformat(), "processing_latency_ms": 10}
        ])

        # Event at 10:25 (after watermark 10:20) should be accepted
        processor.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p2", "encounter_id": "e2",
             "event_timestamp": (base + timedelta(minutes=25)).isoformat(), "processing_latency_ms": 10}
        ])

        tumbling = processor.flush_tumbling()
        assert tumbling[0].event_count == 2

    def test_late_event_beyond_watermark_discarded(self):
        """Events beyond watermark delay are discarded."""
        processor = DuckDbStreamProcessor(watermark_delay_minutes=5)
        base = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)

        # Advance watermark to ~10:30
        processor.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p1", "encounter_id": "e1",
             "event_timestamp": (base + timedelta(minutes=30)).isoformat(), "processing_latency_ms": 10}
        ])

        # Event at 10:10 is 15 min before watermark (10:25), should be discarded
        processor.process_events([
            {"event_type": "encounter_admitted", "patient_id": "p2", "encounter_id": "e2",
             "event_timestamp": (base + timedelta(minutes=10)).isoformat(), "processing_latency_ms": 10}
        ])

        assert processor.discarded_late_count == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])