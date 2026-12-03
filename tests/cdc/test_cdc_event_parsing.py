"""
Tests for CDC event parsing and processing.
"""

import json
import pytest
from datetime import datetime, timezone

from src.cdc.consumer import CDCEvent, CDCProcessor


class TestCDCEventParsing:
    """Tests for CDCEvent parsing from Debezium messages."""

    def test_parse_insert_event(self):
        """Parse a Debezium insert event."""
        payload = {
            "payload": {
                "op": "c",
                "before": None,
                "after": {
                    "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                    "source_system": "EPIC",
                    "native_id": "PAT-001",
                    "gender": "M",
                    "birth_date": "1980-01-15",
                },
                "source": {
                    "version": "2.5.0",
                    "connector": "postgresql",
                    "name": "healthguard_ehr",
                    "ts_ms": 1700000000000,
                    "snapshot": "true",
                    "db": "healthguard_ehr",
                    "schema": "public",
                    "table": "patients",
                    "txId": 12345,
                    "lsn": "123456789",
                    "xmin": None,
                },
                "ts_ms": 1700000000000,
            }
        }

        event = CDCEvent.from_kafka_message(json.dumps(payload).encode())

        assert event.operation == "c"
        assert event.resource_type == "Patient"
        assert event.after is not None
        assert event.before is None
        assert event.after["native_id"] == "PAT-001"
        assert event.source["table"] == "patients"
        assert event.timestamp == 1700000000000
        assert event.lsn == "123456789"
        assert event.tx_id == 12345

    def test_parse_update_event(self):
        """Parse a Debezium update event."""
        payload = {
            "payload": {
                "op": "u",
                "before": {
                    "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                    "gender": "M",
                    "birth_date": "1980-01-15",
                },
                "after": {
                    "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                    "gender": "F",  # Changed
                    "birth_date": "1980-01-15",
                },
                "source": {
                    "table": "patients",
                    "ts_ms": 1700000001000,
                    "txId": 12346,
                    "lsn": "123456790",
                },
                "ts_ms": 1700000001000,
            }
        }

        event = CDCEvent.from_kafka_message(json.dumps(payload).encode())

        assert event.operation == "u"
        assert event.resource_type == "Patient"
        assert event.before is not None
        assert event.after is not None
        assert event.before["gender"] == "M"
        assert event.after["gender"] == "F"

    def test_parse_delete_event(self):
        """Parse a Debezium delete event (soft delete)."""
        payload = {
            "payload": {
                "op": "d",
                "before": {
                    "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                    "gender": "M",
                    "birth_date": "1980-01-15",
                },
                "after": None,
                "source": {
                    "table": "patients",
                    "ts_ms": 1700000002000,
                    "txId": 12347,
                    "lsn": "123456791",
                },
                "ts_ms": 1700000002000,
            }
        }

        event = CDCEvent.from_kafka_message(json.dumps(payload).encode())

        assert event.operation == "d"
        assert event.resource_type == "Patient"
        assert event.before is not None
        assert event.after is None

    def test_parse_snapshot_read_event(self):
        """Parse a Debezium snapshot read event."""
        payload = {
            "payload": {
                "op": "r",
                "before": None,
                "after": {
                    "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                    "gender": "M",
                },
                "source": {
                    "table": "patients",
                    "ts_ms": 1700000003000,
                    "txId": 12348,
                    "lsn": "123456792",
                    "snapshot": "true",
                },
                "ts_ms": 1700000003000,
            }
        }

        event = CDCEvent.from_kafka_message(json.dumps(payload).encode())

        assert event.operation == "r"
        assert event.resource_type == "Patient"
        assert event.before is None
        assert event.after is not None


class TestCDCProcessor:
    """Tests for CDCProcessor event processing."""

    @pytest.fixture
    def processor(self, tmp_path):
        # Create required subdirectories for BronzeWriter
        manifest_dir = tmp_path / "manifests"
        manifest_dir.mkdir(parents=True, exist_ok=True)
        config_path = tmp_path / "config.yaml"
        config_path.write_text("test: config\n")
        return CDCProcessor(bronze_root=tmp_path, manifest_dir=manifest_dir, config_path=config_path)

    def test_process_insert_event(self, processor):
        """Process an insert event."""
        event = CDCEvent(
            operation="c",
            table="patients",
            before=None,
            after={
                "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                "source_system": "EPIC",
                "native_id": "PAT-001",
                "gender": "M",
                "birth_date": "1980-01-15",
            },
            source={"table": "patients", "ts_ms": 1700000000000, "txId": 1, "lsn": "100"},
            timestamp=1700000000000,
        )

        result = processor.process_event(event)
        assert result is True
        assert processor.stats["inserts"] == 1
        assert processor.stats["processed"] == 1

    def test_process_update_event(self, processor):
        """Process an update event."""
        event = CDCEvent(
            operation="u",
            table="patients",
            before={"gender": "M"},
            after={
                "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                "source_system": "EPIC",
                "native_id": "PAT-001",
                "gender": "F",
            },
            source={"table": "patients", "ts_ms": 1700000001000, "txId": 2, "lsn": "101"},
            timestamp=1700000001000,
        )

        result = processor.process_event(event)
        assert result is True
        assert processor.stats["updates"] == 1

    def test_process_delete_event(self, processor):
        """Process a delete event."""
        event = CDCEvent(
            operation="d",
            table="patients",
            before={
                "patient_id": "550e8400-e29b-41d4-a716-446655440000",
                "gender": "M",
            },
            after=None,
            source={"table": "patients", "ts_ms": 1700000002000, "txId": 3, "lsn": "102"},
            timestamp=1700000002000,
        )

        result = processor.process_event(event)
        assert result is True
        assert processor.stats["deletes"] == 1

    def test_unknown_operation(self, processor):
        """Handle unknown operation gracefully."""
        event = CDCEvent(
            operation="x",
            table="patients",
            before=None,
            after={"patient_id": "123"},
            source={"table": "patients", "ts_ms": 1700000000000, "txId": 1, "lsn": "100"},
            timestamp=1700000000000,
        )

        result = processor.process_event(event)
        assert result is False
        # Unknown operations are logged as warnings but don't increment error count
        # (they're handled gracefully, not treated as errors)


class TestCDCEventMapping:
    """Tests for table-to-resource mapping."""

    def test_patients_topic_mapping(self):
        event = CDCEvent(
            operation="c",
            table="patients",
            before=None,
            after={},
            source={"table": "patients"},
            timestamp=0,
        )
        assert event.resource_type == "Patient"

    def test_encounters_topic_mapping(self):
        event = CDCEvent(
            operation="c",
            table="encounters",
            before=None,
            after={},
            source={"table": "encounters"},
            timestamp=0,
        )
        assert event.resource_type == "Encounter"

    def test_conditions_topic_mapping(self):
        event = CDCEvent(
            operation="c",
            table="conditions",
            before=None,
            after={},
            source={"table": "conditions"},
            timestamp=0,
        )
        assert event.resource_type == "Condition"

    def test_observations_topic_mapping(self):
        event = CDCEvent(
            operation="c",
            table="observations",
            before=None,
            after={},
            source={"table": "observations"},
            timestamp=0,
        )
        assert event.resource_type == "Observation"

    def test_unknown_table(self):
        event = CDCEvent(
            operation="c",
            table="unknown",
            before=None,
            after={},
            source={"table": "unknown"},
            timestamp=0,
        )
        assert event.resource_type is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])