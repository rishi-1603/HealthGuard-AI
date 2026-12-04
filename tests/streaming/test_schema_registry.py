"""
Tests for Kafka Schema Registry (DE-009).
Verifies event schema validation against versioned contracts.
"""

import pytest
from datetime import datetime, timezone

from pipeline.streaming.models import ClinicalEvent, ClinicalEventType
from pipeline.streaming.schema_registry import SchemaRegistry, SchemaValidationError


class TestSchemaRegistry:
    """Tests for schema registry validation."""

    @pytest.fixture
    def registry(self):
        return SchemaRegistry(version="1.0.0")

    def test_valid_admitted_event(self, registry):
        """Valid admitted event passes validation."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"department": "ER", "admit_reason": "Chest Pain"},
            source_system="TEST",
        )

        assert registry.validate(event) is True

    def test_valid_observation_event(self, registry):
        """Valid observation event passes validation."""
        event = ClinicalEvent(
            event_id="evt-002",
            event_type="observation_recorded",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={
                "observation_code": "8480-6",
                "observation_name": "Systolic Blood Pressure",
                "value": 120.0,
                "unit": "mmHg",
            },
            source_system="TEST",
        )

        assert registry.validate(event) is True

    def test_valid_medication_event(self, registry):
        """Valid medication event passes validation."""
        event = ClinicalEvent(
            event_id="evt-003",
            event_type="medication_ordered",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"medication_name": "Aspirin", "dose": "81 mg"},
            source_system="TEST",
        )

        assert registry.validate(event) is True

    def test_valid_discharged_event(self, registry):
        """Valid discharge event passes validation."""
        event = ClinicalEvent(
            event_id="evt-004",
            event_type="encounter_discharged",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"disposition": "Home", "outcome": "Recovered", "length_of_stay": 3},
            source_system="TEST",
        )

        assert registry.validate(event) is True


class TestSchemaRegistryValidationErrors:
    """Tests for schema validation errors."""

    @pytest.fixture
    def registry(self):
        return SchemaRegistry(version="1.0.0")

    def test_unknown_event_type(self, registry):
        """Unknown event type raises error."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="unknown_type",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"field": "value"},
            source_system="TEST",
        )

        with pytest.raises(SchemaValidationError) as exc:
            registry.validate(event)
        assert "Unknown event type" in str(exc.value)

    def test_missing_top_level_attribute(self, registry):
        """Missing top-level attribute raises error."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="",  # Missing
            payload={"department": "ER", "admit_reason": "Chest Pain"},
            source_system="TEST",
        )

        with pytest.raises(SchemaValidationError) as exc:
            registry.validate(event)
        assert "encounter_id" in str(exc.value)

    def test_missing_payload_field(self, registry):
        """Missing required payload field raises error."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"department": "ER"},  # Missing admit_reason
            source_system="TEST",
        )

        with pytest.raises(SchemaValidationError) as exc:
            registry.validate(event)
        assert "admit_reason" in str(exc.value)

    def test_payload_field_wrong_type(self, registry):
        """Payload field with wrong type raises error."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="observation_recorded",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={
                "observation_code": "8480-6",
                "observation_name": "Systolic BP",
                "value": "120",  # Should be float/int, not string
                "unit": "mmHg",
            },
            source_system="TEST",
        )

        with pytest.raises(SchemaValidationError) as exc:
            registry.validate(event)
        assert "value" in str(exc.value)
        assert "expected type" in str(exc.value)

    def test_invalid_numeric_value_type(self, registry):
        """Invalid numeric type for observation value."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="observation_recorded",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={
                "observation_code": "8480-6",
                "observation_name": "Systolic BP",
                "value": "not_a_number",
                "unit": "mmHg",
            },
            source_system="TEST",
        )

        with pytest.raises(SchemaValidationError) as exc:
            registry.validate(event)
        assert "value" in str(exc.value)

    def test_none_payload_field(self, registry):
        """None value for required field raises error."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"department": "ER", "admit_reason": None},
            source_system="TEST",
        )

        with pytest.raises(SchemaValidationError) as exc:
            registry.validate(event)
        assert "admit_reason" in str(exc.value)


class TestSchemaRegistryVersion:
    """Tests for schema registry version handling."""

    def test_version_attribute(self):
        """Registry has version attribute."""
        registry = SchemaRegistry(version="2.0.0")
        assert registry.version == "2.0.0"

    def test_default_version(self):
        """Default version is 1.0.0."""
        registry = SchemaRegistry()
        assert registry.version == "1.0.0"


class TestSchemaRegistryEventTypes:
    """Tests that all event types have schema definitions."""

    @pytest.fixture
    def registry(self):
        return SchemaRegistry()

    def test_all_event_types_have_schemas(self, registry):
        """All ClinicalEventType values have schema definitions."""
        for event_type in [
            "encounter_admitted",
            "observation_recorded",
            "medication_ordered",
            "encounter_discharged",
        ]:
            assert event_type in registry._SCHEMAS

    def test_schema_fields_non_empty(self, registry):
        """Each schema has at least one required field."""
        for event_type, schema in registry._SCHEMAS.items():
            assert len(schema) > 0, f"Schema for {event_type} is empty"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])