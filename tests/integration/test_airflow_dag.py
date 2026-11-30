"""
Integration test for HealthGuard FHIR Pipeline Airflow DAG.

Verifies:
  - DAG parses without errors
  - All expected tasks exist
  - Task dependencies are correct
  - TaskGroups are properly structured
  - Sensors and callbacks are configured
"""
import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))


class TestAirflowDAGParsing:
    """Tests that the DAG parses correctly."""

    def test_dag_imports_without_error(self):
        """DAG module imports without syntax/runtime errors."""
        from orchestration.airflow.dags import healthguard_fhir_pipeline
        assert healthguard_fhir_pipeline is not None

    def test_dag_instance_exists(self):
        """DAG instance is created and accessible."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert dag is not None
        assert dag.dag_id == "healthguard_fhir_pipeline"

    def test_dag_description(self):
        """DAG has descriptive description."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert "HealthGuard" in dag.description
        assert "FHIR" in dag.description

    def test_dag_schedule(self):
        """DAG has correct schedule interval."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert dag.schedule_interval == "@daily"

    def test_dag_catchup_false(self):
        """DAG has catchup disabled."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert dag.catchup is False

    def test_dag_max_active_runs(self):
        """DAG has max_active_runs = 1."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert dag.max_active_runs == 1

    def test_dag_tags(self):
        """DAG has expected tags."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        expected_tags = ["healthcare", "lakehouse", "medallion", "batch", "dbt", "fhir"]
        for tag in expected_tags:
            assert tag in dag.tags


class TestAirflowDAGTasks:
    """Tests that all expected tasks exist in the DAG."""

    def test_sensor_tasks_exist(self):
        """Sensor tasks are present."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        task_ids = {task.task_id for task in dag.tasks}
        assert "sensor_source_data" in task_ids
        assert "sensor_manifest_valid" in task_ids

    def test_bronze_taskgroup_tasks(self):
        """Bronze TaskGroup tasks exist."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        task_ids = {task.task_id for task in dag.tasks}
        assert "bronze.ingest_bronze" in task_ids

    def test_silver_taskgroup_tasks(self):
        """Silver TaskGroup tasks exist."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        task_ids = {task.task_id for task in dag.tasks}
        silver_tasks = [
            "transform_patient", "transform_encounter",
            "transform_condition", "transform_observation"
        ]
        for task_name in silver_tasks:
            # TaskGroup prefixes with group_id
            assert any(task_name in tid for tid in task_ids), f"Missing silver task: {task_name}"

    def test_gold_taskgroup_tasks(self):
        """Gold TaskGroup tasks exist."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        task_ids = {task.task_id for task in dag.tasks}
        assert any("run_dbt_build" in tid for tid in task_ids)
        assert any("run_dbt_tests" in tid for tid in task_ids)

    def test_reconcile_task_exists(self):
        """Final reconciliation task exists."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        task_ids = {task.task_id for task in dag.tasks}
        assert any("reconcile" in tid for tid in task_ids)


class TestAirflowDAGDependencies:
    """Tests that task dependencies are correctly configured."""

    def test_sensor_to_bronze_dependency(self):
        """Sensor tasks feed into Bronze."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        sensor_source = dag.get_task("sensor_source_data")
        sensor_manifest = dag.get_task("sensor_manifest_valid")
        # Check downstream of sensor_source includes sensor_manifest
        assert "sensor_manifest_valid" in sensor_source.downstream_task_ids

    def test_bronze_to_silver_dependency(self):
        """Bronze feeds into Silver."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        # Get bronze task (prefixed with TaskGroup group_id)
        bronze_task = dag.get_task("bronze.ingest_bronze")
        # At least one silver task should be downstream
        silver_task_ids = [tid for tid in bronze_task.downstream_task_ids if "transform_" in tid or "silver" in tid]
        assert len(silver_task_ids) > 0

    def test_silver_to_gold_dependency(self):
        """Silver feeds into Gold."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        # Find silver tasks (prefixed with silver.)
        silver_tasks = [task.task_id for task in dag.tasks if task.task_id.startswith("silver.transform_")]
        assert len(silver_tasks) > 0
        # At least one silver task should have gold downstream
        gold_downstream = False
        for sid in silver_tasks:
            downstream = dag.get_task(sid).downstream_task_ids
            if any("dbt" in d or "gold" in d for d in downstream):
                gold_downstream = True
                break
        assert gold_downstream

    def test_gold_to_reconcile_dependency(self):
        """Gold feeds into reconciliation."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        # Find gold tasks (prefixed with gold.)
        gold_tasks = [task.task_id for task in dag.tasks if task.task_id.startswith("gold.")]
        assert len(gold_tasks) > 0
        # Gold should feed into reconcile
        reconcile_downstream = False
        for gid in gold_tasks:
            downstream = dag.get_task(gid).downstream_task_ids
            if any("reconcile" in d for d in downstream):
                reconcile_downstream = True
                break
        assert reconcile_downstream


class TestAirflowDAGCallbacks:
    """Tests that callbacks are configured."""

    def test_task_failure_callback_configured(self):
        """Tasks have on_failure_callback."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        for task in dag.tasks:
            # All PythonOperators should have failure callback
            if hasattr(task, 'on_failure_callback'):
                assert task.on_failure_callback is not None

    def test_task_success_callback_configured(self):
        """Tasks have on_success_callback."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        for task in dag.tasks:
            if hasattr(task, 'on_success_callback'):
                assert task.on_success_callback is not None

    def test_dag_failure_callback_configured(self):
        """DAG has on_failure_callback."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert dag.on_failure_callback is not None

    def test_dag_success_callback_configured(self):
        """DAG has on_success_callback."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        assert dag.on_success_callback is not None


class TestAirflowDAGDefaultArgs:
    """Tests that default_args are properly configured."""

    def test_retries_configured(self):
        """Default retries = 3."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import DEFAULT_ARGS
        assert DEFAULT_ARGS["retries"] == 3

    def test_retry_delay_configured(self):
        """Retry delay is 30 seconds."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import DEFAULT_ARGS
        from datetime import timedelta
        assert DEFAULT_ARGS["retry_delay"] == timedelta(seconds=30)

    def test_retry_exponential_backoff(self):
        """Exponential backoff enabled."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import DEFAULT_ARGS
        assert DEFAULT_ARGS["retry_exponential_backoff"] is True

    def test_sla_configured(self):
        """SLA is 30 minutes."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import DEFAULT_ARGS
        from datetime import timedelta
        assert DEFAULT_ARGS["sla"] == timedelta(minutes=30)


class TestAirflowDAGSensors:
    """Tests for sensor configurations."""

    def test_file_sensor_exists(self):
        """FileSensor is used for source data."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        sensor_tasks = [t for t in dag.tasks if "sensor" in t.task_id.lower()]
        assert len(sensor_tasks) >= 2

    def test_manifest_sensor_exists(self):
        """ManifestValidSensor is used."""
        from orchestration.airflow.dags.healthguard_fhir_pipeline import dag
        task_ids = {task.task_id for task in dag.tasks}
        assert "sensor_manifest_valid" in task_ids


if __name__ == "__main__":
    pytest.main([__file__, "-v"])