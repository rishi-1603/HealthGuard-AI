# HealthGuard 360 - Architecture Documentation

## Overview

HealthGuard 360 is an enterprise-grade healthcare data platform implementing a medallion architecture (Bronze → Silver → Gold) with real-time CDC capabilities, governed AI copilot, and comprehensive observability.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         HEALTHGUARD 360 ARCHITECTURE                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────┐  │
│  │   SOURCES    │───▶│    BRONZE    │───▶│    SILVER    │───▶│   GOLD   │  │
│  │              │    │  (Raw,       │    │  (Clean,     │    │ (Marts,  │  │
│  │ • FHIR R4    │    │  Immutable)  │    │  Validated)  │    │  BI/ML)  │  │
│  │ • HL7        │    │ • SHA-256    │    │ • SCD Type 2 │    │ • dbt    │  │
│  │ • CSV/CSV    │    │   Idempotency│    │ • Quarantine │    │ • Stream │  │
│  └──────────────┘    └──────────────┘    └──────────────┘    └──────────┘  │
│         │                   │                   │                   │       │
│         ▼                   ▼                   ▼                   ▼       │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    ORCHESTRATION & OBSERVABILITY                    │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │   │
│  │  │  Airflow │  │ Debezium │  │  Kafka   │  │  Trust   │            │   │
│  │  │ Orchestr.│  │    CDC   │  │  Stream  │  │  Engine  │            │   │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## System Components

### 1. Data Ingestion Layer (Bronze)

**Technology**: Python, Pandas, PyArrow, DuckDB

**Responsibilities**:
- Raw data ingestion from multiple sources (FHIR R4, HL7, CSV)
- Schema validation against contracts
- SHA-256 hash-based idempotency
- Immutable Parquet storage with metadata manifests

**Key Files**:
- `pipeline/bronze/ingestor.py` - Main ingestion logic
- `pipeline/bronze/schema.py` - Schema contracts
- `pipeline/bronze/manifest.py` - Manifest management
- `pipeline/bronze/writer.py` - Parquet writer with staged commits

**Data Flow**:
```
Source Data → Validation → SHA-256 Hash → Partitioned Parquet → Manifest
```

### 2. Data Transformation Layer (Silver)

**Technology**: Python, Pandas, SQLite/DuckDB

**Responsibilities**:
- Type coercion and schema enforcement
- Clinical reference resolution (Patient/Encounter references)
- 4-pillar Data Quality (Validity, Completeness, Uniqueness, Referential Integrity)
- Quarantine engine for non-compliant records
- SCD Type 2 for dimensional modeling

**Key Files**:
- `pipeline/silver/transformer.py` - Main transformation logic
- `pipeline/silver/quality.py` - 4-pillar DQ engine
- `pipeline/silver/quarantine.py` - Quarantine engine
- `pipeline/silver/references.py` - Reference resolution
- `pipeline/silver/reconciliation.py` - Reconciliation reports

**Data Quality Pillars**:
| Pillar | Checks | Threshold |
|--------|--------|-----------|
| **Validity** | Range checks, enum validation, format | ≥ 98% |
| **Completeness** | Non-null mandatory fields | ≥ 95% |
| **Uniqueness** | Primary key deduplication | ≥ 99% |
| **Ref. Integrity** | FK validation | 100% |

### 3. Analytics Layer (Gold)

**Technology**: dbt, DuckDB, SQL

**Responsibilities**:
- Star schema dimensional modeling
- Clinical & financial marts
- SCD Type 2 dimensions
- Incremental materialization

**Marts**:
| Mart | Description | Grain |
|------|-------------|-------|
| `dim_patient` | Patient demographics (SCD2) | Patient |
| `dim_condition` | Clinical conditions (SCD2) | Condition |
| `dim_facility` | Healthcare facilities (SCD2) | Facility |
| `dim_date` | Calendar dimension | Date |
| `fact_encounter` | Encounter facts | Encounter |
| `fact_observation` | Clinical observations | Observation |
| `fact_pipeline_run` | Pipeline audit | Run |
| `fact_data_quality` | DQ metrics | Batch/Rule |

### 4. Real-time CDC Pipeline

**Technology**: Debezium, Kafka, Kafka Connect

**Architecture**:
```
PostgreSQL (EHR) → WAL → Debezium → Kafka → CDC Consumer → Bronze
```

**Components**:
| Component | Technology | Purpose |
|-----------|------------|---------|
| Source DB | PostgreSQL 16 | Operational EHR |
| CDC Engine | Debezium 2.5 | Log-based CDC |
| Message Bus | Kafka 7.5 | Event streaming |
| Consumer | Python/Kafka | Bronze writer |

**CDC Flow**:
```
PostgreSQL WAL → Debezium → Kafka Topics → CDC Consumer → Bronze Layer
```

### 5. Streaming Layer

**Technology**: Kafka, Python, DuckDB

**Components**:
- `pipeline/streaming/event_generator.py` - Synthetic event generator
- `pipeline/streaming/kafka_transport.py` - Kafka producer/consumer
- `pipeline/streaming/schema_registry.py` - Schema validation
- `pipeline/streaming/stream_processor.py` - Windowed aggregations
- `pipeline/streaming/silver_writer.py` - DuckDB Silver writer

**Windowing**:
- Tumbling windows: 60min
- Sliding windows: 60min/15min
- Watermark delay: 5 minutes
- Late event handling: Discard beyond watermark

### 6. Governed AI Copilot (NL-to-SQL)

**Architecture**:
```
User Question → Guardrails → Metric Catalog → SQLGlot AST Validator → Execute → Synthesize
```

**Guardrails**:
| Layer | Checks |
|-------|--------|
| **Security** | Injection patterns, DDL/DML blocking |
| **Scope** | False premises, out-of-scope topics |
| **Catalog** | Metric matching, parameter extraction |
| **AST Validation** | Read-only, whitelist tables, LIMIT enforcement |

**Metric Catalog** (10 metrics):
1. Overall Readmission Rate
2. Readmission by Condition
3. Average Cost Overall
4. Average Cost by Condition
5. Top Expensive Conditions
6. Average Length of Stay
6. Patient Count by Condition
7. Gender Analytics
8. Patient Satisfaction
9. Discharge Outcomes

### 6. Data Trust & Observability

**Components**:
- `DataTrustEngine` - 4-pillar scoring
- `QuarantineTrendAnalyzer` - Trend analysis
- Streamlit Console - 4-tab dashboard

**Trust Status Tiers**:
| Tier | Score Range | Color |
|------|-------------|-------|
| PRISTINE | ≥ 95% | 🟢 |
| GOOD | 85-94.9% | 🔵 |
| DEGRADED | 70-84.9% | 🟠 |
| CRITICAL | < 70% | 🔴 |

### 7. Orchestration

**Airflow 3.4 DAGs**:
1. `healthguard_fhir_pipeline` - Daily FHIR batch (TaskGroups: bronze, silver, gold, dbt)
2. `healthguard_cdc_sync_dag` - 15-min CDC sync (sensor → extract → reconcile → SCD2 → audit)
3. `healthguard_backfill_dag` - Historical backfill with deduplication

**Airflow 3.4 Architecture**:
- API Server
- Scheduler
- DAG Processor
- Triggerer

### 8. Governed AI Copilot

**Architecture**:
```
Question → Security Guard → False Premise Check → Catalog Match → 
SQLGlot Validator → Execute → Synthesize → Response
```

**Guardrail Layers**:
1. **Security**: 10 injection patterns blocked
2. **False Premise**: 7 unknown conditions blocked
3. **Out-of-Scope**: 6 categories blocked
4. **Catalog Match**: 10 metrics matched
5. **AST Validation**: Read-only, whitelist, limits

## Data Flow Summary

### Batch Pipeline (Daily)
```
00:00  Sensor: Source CSV exists
00:01  Bronze:  Ingest CSV → Parquet (SHA-256 idempotent)
00:05  Silver:  Transform → DQ → Quarantine → Silver Parquet
00:15  Gold:    dbt run → Gold marts (incremental)
00:25  Gold:    dbt test → Quality gates
00:30  Audit:   Reconciliation report + manifest
```

### CDC Pipeline (15-min)
```
*:00  Sensor: WAL activity check
*:01  Extract: Poll Debezium CDC events
*:02  Reconcile: Compact to Silver
*:03  SCD2: Update star schema dimensions
*:04  Audit: CDC reconciliation log
```

### Streaming (Continuous)
```
Event → Kafka → Schema Registry → Stream Processor → 
Windowed Aggregation → Silver Writer → DuckDB
```

## Infrastructure

### Docker Compose Services
| Service | Image | Port | Health Check |
|---------|-------|------|--------------|
| postgres | postgres:16-alpine | 5432 | pg_isready |
| postgres-ehr | postgres:16-alpine | 5433 | pg_isready |
| zookeeper | cp-zookeeper:7.5.0 | 2181 | ruok |
| kafka | cp-kafka:7.5.0 | 9092/29092 | broker-api-versions |
| debezium | debezium/connect:2.5 | 8083 | /connectors |
| airflow-api | apache/airflow:3.4.0 | 8080 | /health |
| airflow-scheduler | apache/airflow:3.4.0 | - | - |
| airflow-dag-processor | apache/airflow:3.4.0 | - | - |
| airflow-triggerer | apache/airflow:3.4.0 | - | - |
| cdc-consumer | custom | - | - |
| dashboard | custom | 8501 | /_stcore/health |

### Network Topology
```
healthguard-net (bridge)
├── postgres (5432)
├── postgres-ehr (5433)
├── zookeeper (2181)
├── kafka (29092/9092)
├── debezium (8083)
├── airflow-* (internal)
├── cdc-consumer
└── dashboard (8501)
```

### Volumes
- `postgres_data` - Airflow metadata
- `postgres_ehr_data` - EHR operational data
- `airflow_logs` - Airflow logs
- `lakehouse_storage` - Bronze/Silver/Gold Parquet
- `kafka_data` - Kafka logs
- `zookeeper_data` - Zookeeper data
- `debezium_data` - Debezium offsets

## Security

### Network Segmentation
```
┌─────────────────────────────────────────────────────────────┐
│                    healthguard-net (bridge)                 │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│  Private    │  Databricks │   Storage   │   Integration    │
│  Subnet     │  Subnet     │   Subnet    │    Subnet        │
│  10.0.1.0/24│ 10.0.2.0/24 │ 10.0.3.0/24 │ 10.0.4.0/24      │
└─────────────┴─────────────┴─────────────┴──────────────────┘
```

### Security Controls
| Layer | Controls |
|-------|----------|
| **Network** | NSGs, Private DNS, Private Endpoints |
| **Identity** | Azure AD, Service Principals, RBAC |
| **Data** | Encryption at rest (CMK), TLS 1.2+ in transit |
| **Application** | SQLGlot AST validation, Read-only copilot |
| **Infrastructure** | Terraform, Key Vault, Private DNS |

## Scaling Strategy

### Horizontal Scaling
| Component | Scaling Method |
|-----------|----------------|
| Airflow Workers | CeleryExecutor / KubernetesExecutor |
| Kafka Consumers | Consumer Groups + Partition Rebalance |
| Spark/DBT | Databricks Autoscale (1-10 workers) |
| CDC Consumer | Partition-aware Consumer Groups |

### Performance Targets
| Metric | Target |
|--------|--------|
| Batch Pipeline (100k) | < 30 min |
| CDC Latency | < 5 min |
| Copilot Latency | < 500ms p95 |
| Data Freshness | < 5 min lag |
| Uptime | 99.9% |

## Disaster Recovery

### Backup Strategy
| Component | Frequency | Retention |
|-----------|-----------|-----------|
| PostgreSQL | Daily | 30 days |
| ADLS Gen2 | Continuous (versioning) | 90 days |
| Kafka | 7 days retention | 7 days |
| Terraform State | Every apply | Versioned |

### Recovery Procedures
| Scenario | RTO | RPO |
|----------|-----|-----|
| Single service failure | 5 min | 0 |
| AZ failure | 30 min | 5 min |
| Region failure | 4 hours | 1 hour |
| Data corruption | 1 hour | 5 min |

---

*Document Version: 1.0 | Last Updated: 2026-12-14 | Owner: Data Engineering*