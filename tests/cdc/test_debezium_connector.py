"""
Tests for Debezium connector configuration and registration.
"""

import json
import pytest
from pathlib import Path


class TestDebeziumConnectorConfig:
    """Tests for Debezium connector configuration."""

    @pytest.fixture
    def config_path(self):
        return Path(__file__).resolve().parent.parent.parent / "config" / "debezium" / "connector-config.json"

    def test_config_file_exists(self, config_path):
        """Connector config file should exist."""
        assert config_path.exists(), f"Config file not found: {config_path}"

    def test_config_valid_json(self, config_path):
        """Config should be valid JSON."""
        with open(config_path) as f:
            config = json.load(f)
        assert isinstance(config, dict)

    def test_required_connector_fields(self, config_path):
        """Config should have required connector fields."""
        with open(config_path) as f:
            config = json.load(f)

        assert "name" in config
        assert config["name"] == "healthguard-ehr-connector"
        assert "config" in config
        connector_config = config["config"]

    def test_postgresql_connector_class(self, config_path):
        """Should use PostgreSQL connector class."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["connector.class"] == "io.debezium.connector.postgresql.PostgresConnector"

    def test_database_connection_config(self, config_path):
        """Database connection should be configured."""
        with open(config_path) as f:
            config = json.load(f)
        c = config["config"]
        assert c["database.hostname"] == "postgres-ehr"
        assert c["database.port"] == "5432"
        assert c["database.dbname"] == "healthguard_ehr"
        assert c["database.server.name"] == "healthguard_ehr"

    def test_table_include_list(self, config_path):
        """Should include all EHR tables."""
        with open(config_path) as f:
            config = json.load(f)
        tables = config["config"]["table.include.list"]
        expected = [
            "public.patients",
            "public.encounters",
            "public.conditions",
            "public.observations",
        ]
        for table in expected:
            assert table in tables, f"Missing table: {table}"

    def test_replication_slot_config(self, config_path):
        """Replication slot should be configured."""
        with open(config_path) as f:
            config = json.load(f)
        c = config["config"]
        assert "slot.name" in c
        assert c["slot.name"] == "healthguard_ehr_slot"
        assert "publication.name" in c
        assert c["publication.name"] == "healthguard_ehr_pub"

    def test_pgoutput_plugin(self, config_path):
        """Should use pgoutput plugin."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["plugin.name"] == "pgoutput"

    def test_snapshot_mode(self, config_path):
        """Snapshot mode should be initial."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["snapshot.mode"] == "initial"

    def test_transforms_configured(self, config_path):
        """Transforms should be configured for unwrapping and metadata."""
        with open(config_path) as f:
            config = json.load(f)
        transforms = config["config"]["transforms"]
        assert "unwrap" in transforms
        assert "addSourceMetadata" in transforms

    def test_tombstone_handling(self, config_path):
        """Tombstones should be handled for soft deletes."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["tombstones.on.delete"] == "true"
        assert config["config"]["delete.events.with.key.only"] == "false"

    def test_error_handling(self, config_path):
        """Error handling with DLQ should be configured."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["errors.tolerance"] == "all"
        assert config["config"]["errors.deadletterqueue.topic.name"] == "healthguard_ehr_dlq"

    def test_heartbeat_config(self, config_path):
        """Heartbeat should be configured."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["heartbeat.interval.ms"] == "10000"
        assert config["config"]["heartbeat.action.query"] == "SELECT 1"

    def test_converter_config(self, config_path):
        """JSON converter without schemas."""
        with open(config_path) as f:
            config = json.load(f)
        assert config["config"]["key.converter"] == "org.apache.kafka.connect.json.JsonConverter"
        assert config["config"]["value.converter"] == "org.apache.kafka.connect.json.JsonConverter"
        assert config["config"]["key.converter.schemas.enable"] == "false"
        assert config["config"]["value.converter.schemas.enable"] == "false"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])