# HealthGuard 360 - Operational Runbook

## Overview

This runbook provides operational procedures for running, monitoring, and troubleshooting the HealthGuard 360 data platform.

---

## Table of Contents

1. [Quick Start](#1-quick-start)
2. [Daily Operations](#2-daily-operations)
3. [Monitoring & Alerting](#3-monitoring--alerting)
4. [Incident Response](#4-incident-response)
5. [Common Procedures](#5-common-procedures)
6. [Disaster Recovery](#6-disaster-recovery)
7. [Maintenance Windows](#7-maintenance-windows)
8. [Contacts](#8-contacts)

---

## 1. Quick Start

### 1.1 Prerequisites

- Docker Desktop / Docker Engine 24+
- Docker Compose v2
- 16GB+ RAM, 50GB+ disk
- GitHub CLI (`gh`) for CI/CD
- Terraform 1.8+ for infrastructure

### 1.2 Local Development Startup

```bash
# Clone repository
git clone https://github.com/rishi-1603/HealthGuard-AI.git
cd HealthGuard-AI

# Start all services
docker-compose up -d

# Verify all services healthy
docker-compose ps
# Should show 8+ containers with "healthy" status

# Verify Airflow
curl http://localhost:8080/health

# Verify Dashboard
curl http://localhost:8501/_stcore/health

# Run initial pipeline
docker-compose exec airflow-api-server airflow dags trigger healthguard_batch_medallion_dag
```

### 1.3 Verify Pipeline

```bash
# Check Airflow UI
open http://localhost:8080

# Check dashboard
open http://localhost:8501

# Run tests
pytest tests/ -p no:forked -k "not test_dbt_models" -q
```

---

## 2. Daily Operations

### 2.1 Morning Checklist (08:00 UTC)

| Task | Command | Expected |
|------|---------|----------|
| Check Airflow DAG runs | `airflow dags list-runs -d healthguard_batch_medallion_dag` | Last run: SUCCESS |
| Check CDC sync | `airflow dags list-runs -d healthguard_cdc_sync_dag` | Last 4 runs: SUCCESS |
| Verify data freshness | `python -m pipeline.data_quality.console` | Lag < 5 min |
| Check quarantine | `docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "SELECT count(*) FROM silver_quarantine WHERE quarantined_at > now() - interval '24 hours'"` | < 10 records |
| Check disk space | `df -h /var/lib/docker` | > 20% free |

### 2.2 Evening Checklist (20:00 UTC)

| Task | Command | Expected |
|------|---------|----------|
| Verify backfill DAG | `airflow dags list-runs -d healthguard_backfill_dag` | Progressing |
| Check CDC lag | `docker exec healthguard-kafka kafka-consumer-groups.sh --bootstrap-server localhost:9092 --group healthguard-cdc-consumer-group --describe` | Lag < 100 |
| Check disk | `docker system df` | < 80% used |
| Review alerts | `grep -i error /var/log/airflow/*.log | tail -20` | No critical errors |

---

## 3. Monitoring & Alerting

### 3.1 Key Metrics

| Metric | Target | Alert Threshold | Dashboard |
|--------|--------|-----------------|-----------|
| **Batch Pipeline Duration** | < 30 min | > 45 min | Airflow UI |
| **CDC Lag** | < 5 min | > 10 min | Kafka Consumer Group |
| **Data Trust Score** | > 95% | < 90% | Streamlit Dashboard |
| **Quarantine Rate** | < 1% | > 5% | Streamlit Dashboard |
| **Airflow SLA** | 100% | Any miss | Airflow UI |
| **CDC Lag** | < 5 min | > 15 min | Kafka Consumer Group |
| **Disk Usage** | < 80% | > 85% | Grafana / `df` |
| **Memory Usage** | < 80% | > 90% | Docker stats |

### 3.2 Alert Channels

| Severity | Channel | Escalation |
|----------|---------|------------|
| **Critical** | PagerDuty + Slack #critical-alerts | 15 min → On-call |
| **Warning** | Slack #data-alerts | 1 hour → Team lead |
| **Info** | Slack #data-ops | Daily digest |

### 3.3 Key Dashboards

| Dashboard | URL | Purpose |
|-----------|-----|---------|
| **Airflow** | http://localhost:8080 | DAG runs, task status, SLA |
| **Data Trust Console** | http://localhost:8501 | Trust score, trends, drift |
| **Kafka** | `kafka-topics.sh` / Confluent Control Center | Topics, lag, throughput |
| **PostgreSQL** | `pg_stat_activity` | Connections, locks, queries |
| **Kafka Connect** | http://localhost:8083 | Connector status |

---

## 4. Incident Response

### 4.1 Severity Classification

| Severity | Definition | Response Time | Escalation |
|----------|------------|---------------|------------|
| **SEV-1** | Data loss, pipeline down, security breach | 15 min | On-call → Lead → VP |
| **SEV-2** | Quality breach, CDC lag > 30min, partial outage | 1 hour | Team lead |
| **SEV-3** | Minor quality issue, single task failure | 4 hours | Engineer |
| **SEV-4** | Cosmetic, documentation | Next sprint | Engineer |

### 4.2 Incident Response Flow

```
1. DETECT
   ├─ Alert fires (PagerDuty/Slack)
   ├─ Acknowledge in PagerDuty (5 min)
   └─ Create incident channel (#incident-XXX)

2. ASSESS
   ├─ Check runbook for known issues
   ├─ Check dashboards (Airflow, Kafka, Dashboard)
   ├─ Determine severity
   └─ Communicate impact in channel

3. MITIGATE
   ├─ Apply runbook procedure
   ├─ If unknown, escalate immediately
   └─ Document actions in incident channel

4. RESOLVE
   ├─ Verify fix
   ├─ Close PagerDuty
   ├─ Post in #incidents-resolved
   └─ Schedule retrospective (SEV-1/2)

5. LEARN
   ├─ Write postmortem (SEV-1/2 within 48h)
   ├─ Add to runbook if new
   └─ Update monitoring if needed
```

### 4.3 Common Incidents & Procedures

#### 4.3.1 Airflow DAG Failure

**Symptoms**: Red DAG in Airflow UI, task red, SLA miss alert

**Diagnosis**:
```bash
# Check task logs
airflow tasks logs healthguard_batch_medallion_dag ingest_bronze 2026-01-15

# Check scheduler logs
docker logs healthguard-airflow-scheduler --tail 100

# Check database
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "SELECT * FROM task_instance WHERE state='failed' ORDER BY end_date DESC LIMIT 10"
```

**Common Fixes**:
| Error | Cause | Fix |
|-------|-------|-----|
| `FileNotFoundError` | Source CSV missing | Check `sensor_backfill_ready`, verify file path |
| `Duplicate key` | Re-run without cleanup | `airflow tasks clear -t ingest_bronze -d healthguard_batch_medallion_dag -s 2026-01-15` |
| `OOM` | Memory limit | Increase `execution_timeout` or `resources` in task |
| `DB Connection` | Postgres down | Check postgres container, restart if needed |

#### 4.3.2 CDC Pipeline Lag

**Symptoms**: Kafka consumer lag > 1000, Debezium connector paused

**Diagnosis**:
```bash
# Check connector status
curl http://localhost:8083/connectors/healthguard-ehr-connector/status

# Check Kafka lag
docker exec healthguard-kafka kafka-consumer-groups.sh --bootstrap-server localhost:9092 --group healthguard-cdc-consumer-group --describe

# Check Debezium logs
docker logs healthguard-debezium --tail 100

# Check PostgreSQL WAL
docker exec healthguard-postgres-ehr psql -U ehr_user -d healthguard_ehr -c "SELECT * FROM pg_replication_slots;"
```

**Common Fixes**:
| Issue | Fix |
|-------|-----|
| Connector paused | `curl -X POST http://localhost:8083/connectors/healthguard-ehr-connector/resume` |
| WAL slot full | `SELECT pg_drop_replication_slot('healthguard_ehr_slot');` then restart connector |
| Schema change | Update Debezium connector config, restart |
| Out of memory | Increase `HEAP_OPTS` in docker-compose |

#### 4.3.3 Data Quality Failure

**Symptoms**: Quarantine count spike, DQ score drop, Silver transform failure

**Diagnosis**:
```bash
# Check quarantine count
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "SELECT count(*), quarantine_reason FROM silver_quarantine WHERE quarantined_at > now() - interval '24 hours' GROUP BY quarantine_reason;"

# Check DQ report
cat reports/data_quality_report.md

# Check Silver transform logs
docker logs healthguard-airflow-scheduler --tail 50 | grep silver
```

**Common Fixes**:
| Issue | Fix |
|-------|-----|
| Schema drift | Update Silver transformer, re-run batch |
| New enum value | Update `ALLOWED_*` in config, re-run |
| Volume spike | Scale Silver writer, increase batch size |

#### 4.3.4 Data Freshness SLA Breach

**Symptoms**: Dashboard shows lag > 24h, Freshness status = CRITICAL_LAG

**Diagnosis**:
```bash
# Check latest data timestamp
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "SELECT max(ingested_at) FROM silver_encounters;"

# Check latest pipeline run
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "SELECT * FROM pipeline_runs WHERE layer='silver' ORDER BY start_ts DESC LIMIT 5;"
```

**Fixes**:
| Cause | Fix |
|-------|-----|
| Pipeline not scheduled | Check Airflow scheduler, trigger manually |
| Upstream source late | Coordinate with source system |
| Pipeline stuck | Clear stuck task, re-run |

---

## 5. Common Procedures

### 5.1 Manual Pipeline Trigger

```bash
# Trigger batch medallion DAG
airflow dags trigger healthguard_batch_medallion_dag

# Trigger CDC sync DAG
airflow dags trigger healthguard_cdc_sync_dag

# Trigger backfill for specific date range
airflow dags trigger healthguard_backfill_dag --conf '{"start_date": "2026-01-01", "end_date": "2026-01-31"}'

# Trigger specific task
airflow tasks run healthguard_batch_medallion_dag ingest_bronze 2026-12-14
```

### 5.2 Clear Stuck Tasks

```bash
# Clear specific task instance
airflow tasks clear -t ingest_bronze -d healthguard_batch_medallion_dag -s 2026-12-14

# Clear all failed tasks for DAG
airflow tasks clear -d healthguard_batch_medallion_dag -s 2026-12-14 -e 2026-12-14 -f

# Clear all tasks for date range
airflow tasks clear -d healthguard_batch_medallion_dag -s 2026-12-01 -e 2026-12-31
```

### 5.3 Backfill Historical Data

```bash
# Trigger backfill DAG with custom range
airflow dags trigger healthguard_backfill_dag --conf '{"start_date": "2025-01-01", "end_date": "2025-12-31"}'

# Monitor backfill progress
airflow dags list-runs -d healthguard_backfill_dag

# Check backfill state
cat data/backfill_state/healthguard_backfill_state.json
```

### 5.4 Register Debezium Connector

```bash
# Register connector
python scripts/register_debezium_connector.py

# Check connector status
curl http://localhost:8083/connectors/healthguard-ehr-connector/status

# Restart connector
curl -X POST http://localhost:8083/connectors/healthguard-ehr-connector/restart

# Delete connector
curl -X DELETE http://localhost:8083/connectors/healthguard-ehr-connector
```

### 5.5 Database Maintenance

```bash
# Vacuum PostgreSQL
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "VACUUM ANALYZE;"

# Check table sizes
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "
SELECT schemaname, tablename, pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
FROM pg_tables WHERE schemaname='public' ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;"

# Check index usage
docker exec healthguard-postgres psql -U airflow -d healthguard_airflow -c "
SELECT * FROM pg_stat_user_indexes WHERE idx_scan = 0 AND schemaname = 'public';"
```

### 5.6 Database Backup/Restore

```bash
# Backup
docker exec healthguard-postgres pg_dump -U airflow healthguard_airflow > backup_$(date +%Y%m%d).sql

# Backup EHR DB
docker exec healthguard-postgres-ehr pg_dump -U ehr_user healthguard_ehr > backup_ehr_$(date +%Y%m%d).sql

# Restore
docker exec -i healthguard-postgres psql -U airflow healthguard_airflow < backup_20261214.sql
```

### 5.7 Kafka Management

```bash
# List topics
docker exec healthguard-kafka kafka-topics.sh --bootstrap-server localhost:9092 --list

# Describe topic
docker exec healthguard-kafka kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic healthguard_ehr.public.patients

# Reset consumer group offset
docker exec healthguard-kafka kafka-consumer-groups.sh --bootstrap-server localhost:9092 --group healthguard-cdc-consumer-group --reset-offsets --to-earliest --execute --topic healthguard_ehr.public.patients

# Delete topic
docker exec healthguard-kafka kafka-topics.sh --bootstrap-server localhost:9092 --delete --topic healthguard_ehr.public.patients
```

### 5.8 Docker Management

```bash
# View logs
docker-compose logs -f airflow-scheduler --tail 100

# Restart service
docker-compose restart airflow-scheduler

# Rebuild and restart
docker-compose up -d --build airflow-scheduler

# Clean up
docker-compose down -v  # WARNING: destroys all data
docker system prune -f  # Clean unused images/volumes
```

---

## 6. Disaster Recovery

### 6.1 Recovery Scenarios

| Scenario | RTO | RPO | Procedure |
|----------|-----|-----|-----------|
| **Single container failure** | 5 min | 0 | Docker restart policy |
| **PostgreSQL corruption** | 30 min | 5 min | Restore from backup |
| **Kafka data loss** | 1 hour | 0 | Replay from source |
| **ADLS Gen2 corruption** | 2 hours | 1 hour | Restore from versioning |
| **Full region outage** | 4 hours | 1 hour | Failover to secondary |

### 6.2 Backup Verification

```bash
# Weekly backup verification (automated in CI)
# Manual verification:
pg_restore --list backup_20261214.sql | head -20

# Test restore to staging
createdb test_restore
pg_restore -d test_restore backup_20261214.sql
```

### 6.3 Failover Procedure

```bash
# 1. Promote standby (if configured)
# 2. Update DNS / connection strings
# 2. Verify application connectivity
# 4. Run smoke tests
pytest tests/ -k "smoke" -v

# 5. Update DNS / load balancer
# 6. Communicate to stakeholders
```

---

## 7. Maintenance Windows

### 7.1 Scheduled Maintenance

| Window | Frequency | Activities | Notification |
|--------|-----------|------------|--------------|
| **Daily** | 03:00-04:00 UTC | Log rotation, vacuum | None |
| **Weekly** | Sunday 02:00-04:00 UTC | Index rebuild, stats update, backup verify | Slack #ops |
| **Monthly** | 1st Sunday 01:00-05:00 UTC | Major version upgrades, security patches | Email + Slack |

### 7.2 Planned Maintenance Procedure

```bash
# 1. Announce maintenance (24h advance)
# 2. Disable Airflow scheduler
docker-compose exec airflow-api-server airflow scheduler stop

# 3. Wait for running tasks to complete (max 30 min)
# 4. Perform maintenance
# 5. Re-enable scheduler
docker-compose exec airflow-api-server airflow scheduler start

# 6. Verify DAGs resume
airflow dags list
```

### 7.3 Emergency Maintenance

```bash
# Emergency stop all pipelines
docker-compose stop airflow-scheduler airflow-dag-processor airflow-triggerer

# Emergency database read-only
docker exec healthguard-postgres psql -U airflow -c "ALTER DATABASE healthguard_airflow SET default_transaction_read_only = on;"

# Restore read-write
docker exec healthguard-postgres psql -U airflow -c "ALTER DATABASE healthguard_airflow SET default_transaction_read_only = off;"
```

---

## 8. Contacts

| Role | Name | Email | Phone | Slack |
|------|------|-------|-------|-------|
| **On-Call Primary** | TBD | oncall@healthguard.ai | +1-xxx-xxx-xxxx | @oncall |
| **On-Call Secondary** | TBD | oncall2@healthguard.ai | +1-xxx-xxx-xxxx | @oncall2 |
| **Data Engineering Lead** | TBD | lead@healthguard.ai | +1-xxx-xxx-xxxx | @data-lead |
| **Platform Engineer** | TBD | platform@healthguard.ai | +1-xxx-xxx-xxxx | @platform |
| **Clinical Data Owner** | TBD | clinical@healthguard.ai | +1-xxx-xxx-xxxx | @clinical |
| **Financial Data Owner** | TBD | financial@healthguard.ai | +1-xxx-xxx-xxxx | @finance |
| **Privacy Officer** | TBD | privacy@healthguard.ai | +1-xxx-xxx-xxxx | @privacy |
| **Security Lead** | TBD | security@healthguard.ai | +1-xxx-xxx-xxxx | @security |
| **Executive Sponsor** | TBD | exec@healthguard.ai | +1-xxx-xxx-xxxx | @exec |

### Escalation Matrix

| Time | SEV-1 | SEV-2 | SEV-3 |
|------|-------|-------|-------|
| **0-15 min** | On-call Primary | Team Lead | Engineer |
| **15-30 min** | + Data Eng Lead | + Data Eng Lead | + Team Lead |
| **30-60 min** | + VP Engineering | + VP Engineering | + Data Eng Lead |
| **1-2 hours** | + CTO | + CTO | + VP Engineering |
| **2+ hours** | + CEO | + CEO | + CTO |

---

## Appendix A: Useful Commands Reference

### Airflow CLI
```bash
# List DAGs
airflow dags list

# Show DAG details
airflow dags show healthguard_batch_medallion_dag

# Trigger DAG
airflow dags trigger healthguard_batch_medallion_dag

# Pause/Unpause DAG
airflow dags pause healthguard_batch_medallion_dag
airflow dags unpause healthguard_batch_medallion_dag

# List task instances
airflow tasks list healthguard_batch_medallion_dag --tree

# Render task
airflow tasks render healthguard_batch_medallion_dag ingest_bronze 2026-12-14
```

### PostgreSQL
```bash
# Connect
docker exec -it healthguard-postgres psql -U airflow -d healthguard_airflow

# Common queries
\dt                          -- List tables
\d silver_encounters         -- Describe table
SELECT * FROM pipeline_runs ORDER BY start_ts DESC LIMIT 10;
```

### Kafka
```bash
# Consumer group lag
kafka-consumer-groups.sh --bootstrap-server localhost:9092 --group healthguard-cdc-consumer-group --describe

# Topic info
kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic healthguard_ehr.public.patients

# Produce test message
echo '{"patient_id":"test"}' | kafka-console-producer.sh --broker-list localhost:9092 --topic test
```

### Docker
```bash
# Container stats
docker stats --no-stream

# Exec into container
docker exec -it healthguard-airflow-scheduler bash

# Copy file from container
docker cp healthguard-postgres:/var/lib/postgresql/data/backup.sql ./backup.sql
```

---

## Appendix B: Version History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-12-14 | Data Engineering | Initial release |

---

*Document Version: 1.0 | Last Updated: 2026-12-14 | Classification: INTERNAL | Owner: Platform Engineering*