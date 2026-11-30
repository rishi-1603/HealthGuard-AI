"""
Airflow Sensors for HealthGuard 360 Pipeline.

Provides custom sensors for the medallion data pipeline:
- FileExistsSensor: Checks if source file exists
- ManifestValidSensor: Checks if Bronze ingestion manifest is valid and committed
"""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, Optional, Callable

from pipeline.orchestration.airflow_compat import BaseSensorOperator

logger = logging.getLogger(__name__)


class FileExistsSensor(BaseSensorOperator):
    """Sensor that checks whether a given file exists on the filesystem.

    Airflow 3.x compatible sensor that polls for file existence.
    """

    def __init__(
        self,
        task_id: str,
        filepath: str,
        poke_interval: int = 10,
        timeout: int = 300,
        soft_fail: bool = False,
        dag: Optional["DAG"] = None,
        on_failure_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_success_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            task_id=task_id,
            poke_interval=poke_interval,
            timeout=timeout,
            soft_fail=False,
            dag=dag,
        )
        self.filepath = filepath
        self.on_failure_callback = on_failure_callback
        self.on_success_callback = on_success_callback

    def poke(self, context: Dict[str, Any]) -> bool:
        from pathlib import Path
        path = Path(self.filepath)
        exists = path.exists()
        logger = logging.getLogger(__name__)
        logger.debug("FileExistsSensor poke: %s exists=%s", self.filepath, exists)
        return exists


class ManifestValidSensor(BaseSensorOperator):
    """Sensor checking if Bronze ingestion manifest exists and is valid (status=COMMITTED)."""

    def __init__(
        self,
        task_id: str,
        manifest_dir: str,
        batch_id: str,
        poke_interval: int = 10,
        timeout: int = 300,
        soft_fail: bool = False,
        dag: Optional["DAG"] = None,
        on_failure_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_success_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            task_id=task_id,
            poke_interval=poke_interval,
            timeout=timeout,
            soft_fail=False,
            dag=dag,
        )
        self.manifest_dir = Path(manifest_dir)
        self.batch_id = batch_id
        self.on_failure_callback = on_failure_callback
        self.on_success_callback = on_success_callback

    def poke(self, context: Dict[str, Any]) -> bool:
        import json
        manifest_file = self.manifest_dir / f"manifest_{self.batch_id}.json"
        if not manifest_file.exists():
            return False
        try:
            with open(manifest_file, "r") as f:
                manifest = json.load(f)
            status = manifest.get("status")
            is_valid = status == "COMMITTED"
            logger = logging.getLogger(__name__)
            logger.debug("ManifestValidSensor poke: %s status=%s valid=%s", manifest_file, manifest.get("status"), is_valid)
            return is_valid
        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning("ManifestValidSensor error: %s", e)
            return False