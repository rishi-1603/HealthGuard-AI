"""
Tests for ClinicalEventGenerator (DE-009).
Verifies synthetic clinical event generation with deterministic IDs.
"""

import pytest
from datetime import datetime, timezone

from pipeline.streaming.event_generator import ClinicalEventGenerator
from pipeline.streaming.models import ClinicalEventType, generate_deterministic_event_id


class TestClinicalEventGenerator:
    """Tests for synthetic clinical event generation."""

    @pytest.fixture
    def generator(self):
        return ClinicalEventGenerator(seed=42)

    def test_generate_admission(self, generator):
        """Generate admission event with all required fields."""
        event = generator.generate_admission(
            patient_id="patient-001",
            encounter_id="enc-001",
        )

        assert event.event_type == ClinicalEventType.ADMITTED
        assert event.patient_id == "patient-001"
        assert event.encounter_id == "enc-001"
        assert "department" in event.payload
        assert "admit_reason" in event.payload
        assert event.payload["department"] in generator.DEPARTMENTS
        assert event.payload["admit_reason"] in generator.ADMIT_REASONS
        assert event.source_system == "HEALTHGUARD_STREAM"

    def test_generate_observation(self, generator):
        """Generate observation/vitals event."""
        event = generator.generate_observation(
            patient_id="patient-001",
            encounter_id="enc-001",
        )

        assert event.event_type == ClinicalEventType.OBSERVATION
        assert event.payload["observation_code"] in [c[0] for c in generator.OBSERVATIONS]
        assert event.payload["observation_name"] in [c[1] for c in generator.OBSERVATIONS]
        assert isinstance(event.payload["value"], float)
        assert event.payload["unit"] in [c[3] for c in generator.OBSERVATIONS]

    def test_generate_observation_custom(self, generator):
        """Generate observation with custom parameters."""
        event = generator.generate_observation(
            patient_id="patient-001",
            encounter_id="enc-001",
            observation_code="8480-6",
            observation_name="Systolic Blood Pressure",
            value=120.0,
            unit="mmHg",
        )

        assert event.payload["observation_code"] == "8480-6"
        assert event.payload["observation_name"] == "Systolic Blood Pressure"
        assert event.payload["value"] == 120.0
        assert event.payload["unit"] == "mmHg"

    def test_generate_medication(self, generator):
        """Generate medication order event."""
        event = generator.generate_medication(
            patient_id="patient-001",
            encounter_id="enc-001",
        )

        assert event.event_type == ClinicalEventType.MEDICATION
        assert "medication_name" in event.payload
        assert "dose" in event.payload
        assert "route" in event.payload
        assert event.payload["medication_name"] in [m[0] for m in generator.MEDICATIONS]

    def test_generate_discharge(self, generator):
        """Generate discharge event."""
        event = generator.generate_discharge(
            patient_id="patient-001",
            encounter_id="enc-001",
        )

        assert event.event_type == ClinicalEventType.DISCHARGED
        assert "disposition" in event.payload
        assert "outcome" in event.payload
        assert "length_of_stay" in event.payload
        assert event.payload["disposition"] in generator.DISPOSITIONS
        assert event.payload["outcome"] in generator.OUTCOMES
        assert isinstance(event.payload["length_of_stay"], int)
        assert 1 <= event.payload["length_of_stay"] <= 10

    def test_generate_encounter_journey(self, generator):
        """Generate complete patient journey with chronological ordering."""
        events = generator.generate_encounter_journey(
            patient_id="patient-001",
            encounter_id="enc-001",
            num_observations=2,
            num_medications=1,
        )

        # Should have: 1 admission + 2 observations + 1 medication + 1 discharge = 5 events
        assert len(events) == 5

        # Verify event types in order
        assert events[0].event_type == ClinicalEventType.ADMITTED
        assert events[1].event_type == ClinicalEventType.OBSERVATION
        assert events[2].event_type == ClinicalEventType.OBSERVATION
        assert events[3].event_type == ClinicalEventType.MEDICATION
        assert events[4].event_type == ClinicalEventType.DISCHARGED

        # Verify chronological ordering
        timestamps = [datetime.fromisoformat(e.event_timestamp) for e in events]
        assert all(timestamps[i] < timestamps[i + 1] for i in range(len(timestamps) - 1))

    def test_deterministic_event_ids(self, generator):
        """Same inputs produce same event IDs (deterministic)."""
        event1 = generator.generate_admission("patient-001", "enc-001", timestamp="2026-01-01T10:00:00+00:00")
        event2 = generator.generate_admission("patient-001", "enc-001", timestamp="2026-01-01T10:00:00+00:00")

        assert event1.event_id == event2.event_id

    def test_different_inputs_produce_different_ids(self, generator):
        """Different inputs produce different event IDs."""
        event1 = generator.generate_admission("patient-001", "enc-001")
        event2 = generator.generate_admission("patient-002", "enc-001")

        assert event1.event_id != event2.event_id

    def test_seed_reproducibility(self):
        """Same seed produces identical sequences."""
        gen1 = ClinicalEventGenerator(seed=123)
        gen2 = ClinicalEventGenerator(seed=123)

        events1 = gen1.generate_encounter_journey("p1", "e1")
        events2 = gen2.generate_encounter_journey("p1", "e1")

        for e1, e2 in zip(events1, events2):
            assert e1.event_id == e2.event_id
            assert e1.event_timestamp == e2.event_timestamp
            assert e1.payload == e2.payload


class TestDeterministicEventId:
    """Tests for deterministic UUIDv5 event ID generation."""

    def test_same_inputs_same_id(self):
        """Identical inputs produce identical UUIDv5."""
        id1 = generate_deterministic_event_id("SYS", "patient-001", "enc-001", "encounter_admitted", "2026-01-01T10:00:00+00:00")
        id2 = generate_deterministic_event_id("SYS", "patient-001", "enc-001", "encounter_admitted", "2026-01-01T10:00:00+00:00")
        assert id1 == id2

    def test_different_inputs_different_id(self):
        """Different inputs produce different UUIDv5."""
        id1 = generate_deterministic_event_id("SYS", "patient-001", "enc-001", "encounter_admitted", "2026-01-01T10:00:00+00:00")
        id2 = generate_deterministic_event_id("SYS", "patient-002", "enc-002", "encounter_admitted", "2026-01-01T10:00:00+00:00")
        assert id1 != id2

    def test_different_event_type_different_id(self):
        """Different event types produce different IDs."""
        id1 = generate_deterministic_event_id("SYS", "patient-001", "enc-001", "encounter_admitted", "2026-01-01T10:00:00+00:00")
        id2 = generate_deterministic_event_id("SYS", "patient-001", "enc-001", "observation_recorded", "2026-01-01T10:00:00+00:00")
        assert id1 != id2

    def test_uuid_format(self):
        """Generated IDs are valid UUID format."""
        id_str = generate_deterministic_event_id("SYS", "patient-001", "enc-001", "encounter_admitted", "2026-01-01T10:00:00+00:00")
        # Should be valid UUID format (36 chars with 4 hyphens)
        assert len(id_str) == 36
        assert id_str.count("-") == 4


if __name__ == "__main__":
    pytest.main([__file__, "-v"])