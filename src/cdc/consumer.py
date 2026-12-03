"""
HealthGuard CDC Consumer

Consumes Debezium events from Kafka and writes to Bronze layer.
Handles inserts, updates, and soft deletes from PostgreSQL EHR database.
"""

import json
import logging
import os
import signal
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from kafka import KafkaConsumer
from kafka.errors import KafkaError

# Add project root and src to path for imports
project_root = Path(__file__).resolve().parent.parent.parent
src_root = project_root / "src"
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_root))

from pipeline.config import PipelineConfig
from healthguard.bronze.writer import BronzeWriter

logger = logging.getLogger(__name__)

# Table mapping from Kafka topics to Bronze resource types
TOPIC_TO_RESOURCE = {
    "healthguard_ehr.public.patients": "Patient",
    "healthguard_ehr.public.encounters": "Encounter",
    "healthguard_ehr.public.conditions": "Condition",
    "healthguard_ehr.public.observations": "Observation",
}

# Operation types
OP_CREATE = "c"
OP_READ = "r"
OP_UPDATE = "u"
OP_DELETE = "d"


@dataclass
class CDCEvent:
    """Parsed CDC event from Debezium."""
    operation: str  # c, u, d, r
    table: str
    before: Optional[Dict[str, Any]]
    after: Optional[Dict[str, Any]]
    source: Dict[str, Any]
    timestamp: int
    transaction: Optional[Dict[str, Any]] = None

    @classmethod
    def from_kafka_message(cls, message_value: bytes) -> "CDCEvent":
        """Parse Debezium event from Kafka message."""
        data = json.loads(message_value.decode("utf-8"))
        payload = data.get("payload", {})
        return cls(
            operation=payload.get("op", ""),
            table=payload.get("source", {}).get("table", ""),
            before=payload.get("before"),
            after=payload.get("after"),
            source=payload.get("source", {}),
            timestamp=payload.get("ts_ms", 0),
            transaction=payload.get("transaction"),
        )

    @property
    def resource_type(self) -> Optional[str]:
        """Get FHIR resource type from table name."""
        # Extract table name from source (e.g., "healthguard_ehr.public.patients" -> "patients")
        table = self.source.get("table", "")
        topic = f"healthguard_ehr.public.{table}"
        return TOPIC_TO_RESOURCE.get(topic)

    @property
    def lsn(self) -> Optional[str]:
        """Get LSN from source."""
        return self.source.get("lsn")

    @property
    def tx_id(self) -> Optional[int]:
        """Get transaction ID from source."""
        return self.source.get("txId")


class CDCProcessor:
    """Processes CDC events and writes to Bronze layer."""

    def __init__(
        self,
        bronze_root: Path,
        config: Optional[PipelineConfig] = None,
        manifest_dir: Optional[Path] = None,
        config_path: Optional[Path] = None,
    ):
        self.bronze_root = bronze_root
        self.config = config or PipelineConfig()
        self.writer = BronzeWriter(
            bronze_root=bronze_root,
            manifest_dir=manifest_dir or bronze_root / "manifests",
            config_path=config_path or bronze_root / "config.yaml",
        )
        self.stats = {"processed": 0, "inserts": 0, "updates": 0, "deletes": 0, "errors": 0}
        # Buffer for batching records by resource type
        self._buffer: Dict[str, List[Dict]] = defaultdict(list)

    def process_event(self, event: CDCEvent) -> bool:
        """Process a single CDC event. Returns True if successful."""
        try:
            resource_type = event.resource_type
            if not resource_type:
                logger.warning(f"Unknown table: {event.table}")
                return False

            if event.operation == OP_CREATE:
                return self._handle_insert(event, resource_type)
            elif event.operation == OP_UPDATE:
                return self._handle_update(event, resource_type)
            elif event.operation == OP_DELETE:
                return self._handle_delete(event, resource_type)
            elif event.operation == OP_READ:
                # Snapshot read - treat as insert
                return self._handle_insert(event, resource_type)
            else:
                logger.warning(f"Unknown operation: {event.operation}")
                return False
        except Exception as e:
            logger.error(f"Error processing event: {e}", exc_info=True)
            self.stats["errors"] += 1
            return False

    def _handle_insert(self, event: CDCEvent, resource_type: str) -> bool:
        """Handle insert/snapshot event."""
        record = event.after
        if not record:
            logger.warning("Insert event has no 'after' data")
            return False

        # Add CDC metadata
        record["_cdc_operation"] = "INSERT"
        record["_cdc_timestamp"] = event.timestamp
        record["_cdc_lsn"] = event.lsn
        record["_cdc_tx_id"] = event.tx_id

        self._buffer[resource_type].append(record)
        self.stats["inserts"] += 1
        self.stats["processed"] += 1
        return True

    def _handle_update(self, event: CDCEvent, resource_type: str) -> bool:
        """Handle update event."""
        record = event.after
        if not record:
            logger.warning("Update event has no 'after' data")
            return False

        # Add CDC metadata
        record["_cdc_operation"] = "UPDATE"
        record["_cdc_timestamp"] = event.timestamp
        record["_cdc_lsn"] = event.lsn
        record["_cdc_tx_id"] = event.tx_id

        self._buffer[resource_type].append(record)
        self.stats["updates"] += 1
        self.stats["processed"] += 1
        return True

    def _handle_delete(self, event: CDCEvent, resource_type: str) -> bool:
        """Handle delete event (soft delete in Bronze)."""
        record = event.before
        if not record:
            logger.warning("Delete event has no 'before' data")
            return False

        # Mark as deleted
        record["_cdc_operation"] = "DELETE"
        record["_cdc_timestamp"] = event.timestamp
        record["_cdc_lsn"] = event.lsn
        record["_cdc_tx_id"] = event.tx_id
        record["_is_deleted"] = True
        record["_deleted_at"] = datetime.now(timezone.utc).isoformat()

        self._buffer[resource_type].append(record)
        self.stats["deletes"] += 1
        self.stats["processed"] += 1
        return True

    def flush(self) -> bool:
        """Flush buffered records to Bronze layer."""
        if not self._buffer:
            return True

        try:
            # Group by resource type
            records_by_type = {rt: records for rt, records in self._buffer.items() if records}
            if not records_by_type:
                return True

            # Use a dummy source file list for CDC batches
            source_files = [Path(f"cdc_batch_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.ndjson")]

            batch_id = self.writer.write_batch(
                source_files=list(records_by_type.keys()),
                records_by_type=records_by_type,
            )
            if batch_id:
                logger.info(f"Flushed CDC batch {batch_id} with {sum(len(v) for v in self._buffer.values())} records")
            self._buffer.clear()
            return True
        except Exception as e:
            logger.error(f"Error flushing CDC buffer: {e}", exc_info=True)
            self.stats["errors"] += 1
            return False

    def get_stats(self) -> Dict[str, int]:
        return self.stats.copy()


class CDCClient:
    """Main CDC consumer client."""

    def __init__(self):
        self.running = False
        self.consumer: Optional[KafkaConsumer] = None
        self.processor: Optional[CDCProcessor] = None

        # Configuration from environment
        self.bootstrap_servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:29092")
        self.group_id = os.getenv("KAFKA_GROUP_ID", "healthguard-cdc-consumer-group")
        self.topics = os.getenv("KAFKA_TOPICS", "").split(",")
        self.bronze_path = Path(os.getenv("BRONZE_PATH", "/data/lakehouse/bronze"))

        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )

    def setup(self):
        """Initialize Kafka consumer and processor."""
        if not self.topics or self.topics == [""]:
            logger.error("No Kafka topics configured")
            return False

        logger.info(f"Connecting to Kafka at {self.bootstrap_servers}")
        logger.info(f"Subscribing to topics: {self.topics}")

        self.consumer = KafkaConsumer(
            *self.topics,
            bootstrap_servers=self.bootstrap_servers,
            group_id=self.group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            auto_commit_interval_ms=5000,
            value_deserializer=lambda m: m,  # Raw bytes, we decode manually
            key_deserializer=lambda m: m.decode("utf-8") if m else None,
            max_poll_records=500,
            max_poll_interval_ms=300000,
            session_timeout_ms=30000,
            heartbeat_interval_ms=10000,
        )

        self.processor = CDCProcessor(bronze_root=self.bronze_path)
        logger.info("CDC consumer initialized successfully")
        return True

    def run(self):
        """Main consumption loop."""
        if not self.setup():
            return 1

        self.running = True
        logger.info("Starting CDC consumption loop...")

        # Handle shutdown signals
        signal.signal(signal.SIGTERM, self._shutdown)
        signal.signal(signal.SIGINT, self._shutdown)

        try:
            flush_interval = 0
            while self.running:
                try:
                    # Poll for messages
                    records = self.consumer.poll(timeout_ms=1000)
                    for topic_partition, messages in records.items():
                        for message in messages:
                            if not self.running:
                                break

                            try:
                                event = CDCEvent.from_kafka_message(message.value)
                                success = self.processor.process_event(event)
                                if not success:
                                    logger.warning(f"Failed to process event from {message.topic}")
                            except Exception as e:
                                logger.error(f"Error processing message: {e}", exc_info=True)
                                self.processor.stats["errors"] += 1

                        # Log stats periodically
                        if self.processor.stats["processed"] % 100 == 0 and self.processor.stats["processed"] > 0:
                            logger.info(f"Stats: {self.processor.get_stats()}")

                    # Flush buffer periodically
                    flush_interval += 1
                    if flush_interval >= 100:  # Flush every ~100 polls
                        self.processor.flush()
                        flush_interval = 0

                except KafkaError as e:
                    logger.error(f"Kafka error: {e}")
                    if not self.running:
                        break
                    time.sleep(5)  # Back off on error

        finally:
            # Final flush
            self.processor.flush()
            self.cleanup()
            logger.info(f"Final stats: {self.processor.get_stats()}")

        return 0

    def _shutdown(self, signum, frame):
        logger.info("Shutdown signal received")
        self.running = False

    def cleanup(self):
        if self.consumer:
            self.consumer.close()
            logger.info("Kafka consumer closed")


def main():
    """Entry point for CDC consumer."""
    client = CDCClient()
    return client.run()


if __name__ == "__main__":
    sys.exit(main())