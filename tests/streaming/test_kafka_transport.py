"""
Tests for Kafka streaming transport (DE-009).
Verifies partition routing, idempotent producer, and consumer behavior.
"""

import pytest
from datetime import datetime, timezone

from pipeline.streaming.models import ClinicalEvent, ClinicalEventType, generate_deterministic_event_id
from pipeline.streaming.kafka_transport import (
    KafkaPartitionRouter,
    InMemoryKafkaBroker,
    IdempotentKafkaProducer,
    KafkaConsumer,
    RecordMetadata,
)
from pipeline.streaming.schema_registry import SchemaRegistry
from pipeline.streaming.models import ClinicalEvent


class TestKafkaPartitionRouter:
    """Tests for consistent partition routing."""

    def test_consistent_routing(self):
        """Same partition key always routes to same partition."""
        router = KafkaPartitionRouter(num_partitions=4)
        key = "patient-001"

        partitions = [router.get_partition("topic", key) for _ in range(100)]
        assert all(p == partitions[0] for p in partitions)

    def test_different_keys_different_partitions(self):
        """Different keys can route to different partitions."""
        router = KafkaPartitionRouter(num_partitions=4)
        partitions = {router.get_partition("topic", f"patient-{i}") for i in range(100)}
        # With 4 partitions and 100 keys, should hit multiple partitions
        assert len(partitions) > 1

    def test_single_partition_router(self):
        """Router with 1 partition always returns 0."""
        router = KafkaPartitionRouter(num_partitions=1)
        assert router.get_partition("topic", "any-key") == 0


class TestInMemoryKafkaBroker:
    """Tests for in-memory Kafka broker."""

    def test_append_and_fetch(self):
        """Append and fetch messages from broker."""
        broker = InMemoryKafkaBroker(num_partitions=2)
        broker.append("topic", 0, "key1", {"data": "value1"})
        broker.append("topic", 0, "key2", {"data": "value2"})

        msgs = broker.get_messages("topic", 0)
        assert len(msgs) == 2
        assert msgs[0].value == {"data": "value1"}
        assert msgs[1].value == {"data": "value2"}

    def test_fetch_with_offset(self):
        """Fetch messages starting from specific offset."""
        broker = InMemoryKafkaBroker(num_partitions=1)
        for i in range(5):
            broker.append("topic", 0, f"key{i}", {"idx": i})

        # Fetch from offset 2
        msgs = broker.fetch("topic", 0, start_offset=2, max_records=10)
        assert len(msgs) == 3
        assert msgs[0].value["idx"] == 2
        assert msgs[-1].value["idx"] == 4

    def test_commit_and_get_offset(self):
        """Commit and retrieve consumer group offsets."""
        broker = InMemoryKafkaBroker(num_partitions=2)
        broker.append("topic", 0, "k1", {"v": 1})
        broker.append("topic", 1, "k2", {"v": 2})

        broker.commit_offset("group1", "topic", 0, 5)
        broker.commit_offset("group1", "topic", 1, 3)

        assert broker.get_committed_offset("group1", "topic", 0) == 5
        assert broker.get_committed_offset("group1", "topic", 1) == 3
        # Different group has default offset 0
        assert broker.get_committed_offset("group2", "topic", 0) == 0


class TestIdempotentKafkaProducer:
    """Tests for idempotent Kafka producer."""

    @pytest.fixture
    def broker(self):
        return InMemoryKafkaBroker(num_partitions=4)

    @pytest.fixture
    def producer(self, broker):
        return IdempotentKafkaProducer(broker=broker)

    def test_send_new_event(self, producer):
        """Send a new event successfully."""
        event = ClinicalEvent(
            event_id="evt-001",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"department": "ER", "admit_reason": "Chest Pain"},
            source_system="TEST",
        )

        meta = producer.send("healthguard.events", event)

        assert isinstance(meta, RecordMetadata)
        assert meta.topic == "healthguard.events"
        assert meta.partition >= 0
        assert meta.partition < 4
        assert meta.offset == 0
        assert meta.sequence_number == 0
        assert meta.delivered is True
        assert meta.duplicate is False

    def test_idempotent_duplicate_detection(self, producer):
        """Duplicate event IDs are detected and return cached metadata."""
        event = ClinicalEvent(
            event_id="evt-dup-001",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="patient-001",
            encounter_id="enc-001",
            payload={"department": "ER", "admit_reason": "Chest Pain"},
            source_system="TEST",
        )

        meta1 = producer.send("healthguard.events", event)
        meta2 = producer.send("healthguard.events", event)

        # Should return same metadata, marked as duplicate
        assert meta1.topic == meta2.topic
        assert meta1.partition == meta2.partition
        assert meta1.offset == meta2.offset
        assert meta2.duplicate is True
        assert meta1.duplicate is False

    def test_monotonic_sequence_numbers(self, producer):
        """Sequence numbers increment per topic-partition."""
        event1 = ClinicalEvent(
            event_id="evt-1",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="p1",
            encounter_id="e1",
            payload={"department": "ER", "admit_reason": "Chest Pain"},
        )
        event2 = ClinicalEvent(
            event_id="evt-2",
            event_type="encounter_admitted",
            event_timestamp="2026-01-01T10:00:00+00:00",
            patient_id="p1",  # Same patient -> same partition
            encounter_id="e2",
            payload={"department": "ER", "admit_reason": "Chest Pain"},
        )

        meta1 = producer.send("healthguard.events", event1)
        meta2 = producer.send("healthguard.events", event2)

        # Same partition, sequence should increment
        assert meta2.sequence_number == meta1.sequence_number + 1


class TestKafkaConsumer:
    """Tests for Kafka consumer with offset management."""

    def test_poll_and_commit_offsets(self):
        """Consumer polls messages and commits offsets."""
        broker = InMemoryKafkaBroker(num_partitions=2)
        producer = IdempotentKafkaProducer(broker)

        # Produce some messages
        for i in range(5):
            event = ClinicalEvent(
                event_id=f"evt-{i}",
                event_type="encounter_admitted",
                event_timestamp="2026-01-01T10:00:00+00:00",
                patient_id=f"patient-{i}",
                encounter_id=f"enc-{i}",
                payload={"department": "ER", "admit_reason": "Chest Pain"},
                source_system="TEST",
            )
            producer.send("healthguard.events", event)

        consumer = KafkaConsumer(broker, "healthguard.events", "test-group")
        messages = consumer.poll(max_records=10)

        assert len(messages) == 5

        # Offsets should be committed
        assert broker.get_committed_offset("test-group", "healthguard.events", 0) > 0
        assert broker.get_committed_offset("test-group", "healthguard.events", 1) > 0

    def test_poll_respects_max_records(self):
        """Consumer respects max_records limit."""
        broker = InMemoryKafkaBroker(num_partitions=1)
        producer = IdempotentKafkaProducer(broker)

        for i in range(10):
            event = ClinicalEvent(
                event_id=f"evt-{i}",
                event_type="encounter_admitted",
                event_timestamp="2026-01-01T10:00:00+00:00",
                patient_id=f"patient-{i}",
                encounter_id=f"enc-{i}",
                payload={"department": "ER", "admit_reason": "Chest Pain"},
                source_system="TEST",
            )
            producer.send("healthguard.events", event)

        consumer = KafkaConsumer(broker, "healthguard.events", "test-group")
        messages = consumer.poll(max_records=3)

        assert len(messages) == 3

    def test_consumer_offset_isolation(self):
        """Different consumer groups have independent offsets."""
        broker = InMemoryKafkaBroker(num_partitions=1)
        producer = IdempotentKafkaProducer(broker)

        for i in range(5):
            event = ClinicalEvent(
                event_id=f"evt-{i}",
                event_type="encounter_admitted",
                event_timestamp="2026-01-01T10:00:00+00:00",
                patient_id=f"patient-{i}",
                encounter_id=f"enc-{i}",
                payload={"department": "ER", "admit_reason": "Chest Pain"},
                source_system="TEST",
            )
            producer.send("healthguard.events", event)

        consumer1 = KafkaConsumer(broker, "healthguard.events", "group1")
        consumer2 = KafkaConsumer(broker, "healthguard.events", "group2")

        messages1 = consumer1.poll(max_records=3)
        assert len(messages1) == 3

        # Group2 should still see all 5 messages
        messages2 = consumer2.poll(max_records=10)
        assert len(messages2) == 5


class TestPartitionKeyRouting:
    """Tests for partition key routing consistency."""

    def test_same_patient_same_partition(self):
        """Events for same patient route to same partition."""
        broker = InMemoryKafkaBroker(num_partitions=4)
        producer = IdempotentKafkaProducer(broker)

        for i in range(10):
            event = ClinicalEvent(
                event_id=f"evt-{i}",
                event_type="encounter_admitted",
                event_timestamp="2026-01-01T10:00:00+00:00",
                patient_id="patient-001",  # Same patient
                encounter_id=f"enc-{i}",
                payload={"department": "ER", "admit_reason": "Chest Pain"},
                source_system="TEST",
            )
            producer.send("healthguard.events", event)

        # All events should be in same partition
        partition_counts = {}
        for p in range(4):
            msgs = broker.get_messages("healthguard.events", p)
            if msgs:
                partition_counts[p] = len(msgs)

        assert len(partition_counts) == 1  # All in one partition


if __name__ == "__main__":
    pytest.main([__file__, "-v"])