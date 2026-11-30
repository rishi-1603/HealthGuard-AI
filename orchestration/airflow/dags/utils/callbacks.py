"""
Airflow Callbacks for HealthGuard 360 Pipeline.

Provides callback functions for task and DAG lifecycle events:
- on_failure_callback: Task failure alerts with context
- on_success_callback: Task success metrics
- dag_on_failure_callback: DAG failure alerts
- dag_on_success_callback: DAG success metrics
- sla_miss_callback: SLA miss alerts
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict

logger = logging.getLogger(__name__)


def on_failure_callback(context: Dict[str, Any]) -> None:
    """Called when a task fails after all retries.

    Logs detailed failure information for alerting.
    """
    task_instance = context.get("task_instance")
    dag_run = context.get("dag_run")
    exception = context.get("exception")

    task_id = task_instance.task_id if task_instance else "unknown"
    dag_id = dag_run.dag_id if dag_run else "unknown"
    execution_date = dag_run.execution_date if dag_run else "unknown"
    try_number = task_instance.try_number if task_instance else 0

    error_msg = str(exception) if exception else "Unknown error"

    logger.error(
        "TASK FAILURE | dag_id=%s task_id=%s execution_date=%s try_number=%d error=%s",
        dag_id, task_id, execution_date, try_number, error_msg
    )

    # In production, integrate with alerting system (PagerDuty, Slack, email, etc.)
    # Example:
    # send_alert(
    #     title=f"HealthGuard Pipeline Failure: {dag_id}.{task_id}",
    #     message=f"Task {task_id} failed at {datetime.now(timezone.utc).isoformat()}",
    #     severity="critical",
    #     details={
    #         "dag_id": dag_id,
    #         "task_id": task_id,
    #         "execution_date": str(execution_date),
    #         "try_number": try_number,
    #         "error": error_msg,
    #     }
    # )


def on_success_callback(context: Dict[str, Any]) -> None:
    """Called when a task succeeds.

    Logs success metrics for monitoring.
    """
    task_instance = context.get("task_instance")
    dag_run = context.get("dag_run")

    task_id = task_instance.task_id if task_instance else "unknown"
    dag_id = dag_run.dag_id if dag_run else "unknown"
    execution_date = dag_run.execution_date if dag_run else "unknown"
    duration = task_instance.duration if task_instance else 0

    logger.info(
        "TASK SUCCESS | dag_id=%s task_id=%s execution_date=%s duration=%.2fs",
        dag_id, task_id, execution_date, duration
    )

    # In production, emit metrics to Prometheus/DataDog/etc.
    # Example:
    # metrics.increment("healthguard.task.success", tags={"dag_id": dag_id, "task_id": task_id})
    # metrics.timing("healthguard.task.duration", duration, tags={"dag_id": dag_id, "task_id": task_id})


def dag_on_failure_callback(context: Dict[str, Any]) -> None:
    """Called when the DAG fails (all tasks failed or critical task failed).

    Sends critical alert for DAG failure.
    """
    dag_run = context.get("dag_run")
    exception = context.get("exception")

    dag_id = dag_run.dag_id if dag_run else "unknown"
    execution_date = dag_run.execution_date if dag_run else "unknown"
    error_msg = str(exception) if exception else "Unknown DAG failure"

    logger.critical(
        "DAG FAILURE | dag_id=%s execution_date=%s error=%s",
        dag_id, execution_date, error_msg
    )

    # In production, send critical alert
    # send_alert(
    #     title=f"CRITICAL: HealthGuard Pipeline DAG Failed: {dag_id}",
    #     message=f"DAG {dag_id} failed at {datetime.now(timezone.utc).isoformat()}",
    #     severity="critical",
    #     details={
    #         "dag_id": dag_id,
    #         "execution_date": str(execution_date),
    #         "error": error_msg,
    #     }
    # )


def dag_on_success_callback(context: Dict[str, Any]) -> None:
    """Called when the DAG completes successfully.

    Logs DAG completion metrics.
    """
    dag_run = context.get("dag_run")

    dag_id = dag_run.dag_id if dag_run else "unknown"
    execution_date = dag_run.execution_date if dag_run else "unknown"
    duration = dag_run.duration if dag_run else 0

    logger.info(
        "DAG SUCCESS | dag_id=%s execution_date=%s duration=%.2fs",
        dag_id, execution_date, duration
    )

    # In production, emit DAG success metrics
    # metrics.increment("healthguard.dag.success", tags={"dag_id": dag_id})
    # metrics.timing("healthguard.dag.duration", duration, tags={"dag_id": dag_id})


def sla_miss_callback(context: Dict[str, Any]) -> None:
    """Called when a task or DAG misses its SLA.

    Sends SLA miss alert.
    """
    task_instance = context.get("task_instance")
    dag_run = context.get("dag_run")

    task_id = task_instance.task_id if task_instance else "unknown"
    dag_id = dag_run.dag_id if dag_run else "unknown"
    execution_date = dag_run.execution_date if dag_run else "unknown"

    logger.warning(
        "SLA MISS | dag_id=%s task_id=%s execution_date=%s",
        dag_id, task_id, execution_date
    )

    # In production, send SLA alert
    # send_alert(
    #     title=f"SLA Miss: {dag_id}.{task_id}",
    #     message=f"Task {task_id} in DAG {dag_id} missed SLA at {datetime.now(timezone.utc).isoformat()}",
    #     severity="warning",
    #     details={
    #         "dag_id": dag_id,
    #         "task_id": task_id,
    #         "execution_date": str(execution_date),
    #     }
    # )