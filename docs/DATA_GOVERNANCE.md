# HealthGuard 360 - Data Governance Framework

## Overview

This document defines the data governance framework for HealthGuard 360, establishing policies, standards, and procedures for data management across the platform.

---

## 1. Data Governance Organization

### 1.1 Roles & Responsibilities

| Role | Responsibility | Owner |
|------|----------------|-------|
| **Data Steward** | Define data standards, resolve quality issues | Data Engineering Lead |
| **Data Owner** | Business accountability for data domains | Clinical Operations Director |
| **Data Custodian** | Technical implementation & operations | Platform Engineering |
| **Data Consumer** | Business users, analysts, ML engineers | Analytics Team |
| **Privacy Officer** | HIPAA/GDPR compliance, access control | Compliance Officer |

### 1.2 Governance Committee

| Meeting | Frequency | Attendees | Purpose |
|---------|-----------|-----------|---------|
| **Data Governance Council** | Monthly | Stewards, Owners, Custodians | Policy decisions, issue escalation |
| **Data Quality Review** | Weekly | Stewards, Engineers | DQ metrics, quarantine review |
| **Schema Change Review** | Per change | Stewards, Engineers | Schema evolution approval |

---

## 2. Data Classification & Handling

### 2.1 Data Sensitivity Levels

| Level | Definition | Examples | Access Control | Retention |
|-------|------------|----------|----------------|-----------|
| **PUBLIC** | Non-sensitive, publishable | Aggregated metrics, public reports | All authenticated users | 7 years |
| **INTERNAL** | Business operations data | Metrics, reports, dashboards | Role-based (analysts, managers) | 7 years |
| **CONFIDENTIAL** | PII, clinical data | Patient records, encounters | Role-based + MFA (clinicians, analysts) | 10 years |
| **RESTRICTED** | Highly sensitive | SSN, genetic data, mental health | Need-to-know + audit logging | 10 years + legal hold |

### 2.2 Data Handling Requirements

| Classification | Encryption | Access Logging | Sharing | Disposal |
|----------------|------------|----------------|---------|----------|
| PUBLIC | TLS 1.2+ | Basic | Unrestricted | Standard |
| INTERNAL | TLS 1.2+ | Standard | Internal only | Secure delete |
| CONFIDENTIAL | AES-256 + TLS 1.3 | Detailed audit | Authorized roles only | Crypto-shred |
| RESTRICTED | AES-256 + TLS 1.3 + HSM | Real-time SIEM | Approved only + approval workflow | Crypto-shred + cert |

---

## 3. Data Quality Management

### 3.1 Quality Dimensions & Thresholds

| Dimension | Definition | Measurement | Threshold | Severity |
|-------------|------------|-------------|-----------|----------|
| **Validity** | Conformance to domain constraints | % records passing rules | ≥ 98% | CRITICAL |
| **Completeness** | Non-null mandatory fields | % non-null mandatory | ≥ 95% | HIGH |
| **Uniqueness** | Primary key deduplication | % unique PK | ≥ 99% | HIGH |
| **Referential Integrity** | FK validity | % valid FKs | 100% | CRITICAL |
| **Timeliness** | Data freshness | Lag minutes | ≤ 24h | WARNING |
| **Consistency** | Cross-system agreement | Cross-system match % | ≥ 99% | MEDIUM |

### 3.2 Quality Gates

| Gate | Trigger | Action | Owner |
|------|---------|--------|-------|
| **Bronze Ingest** | Schema validation failure | Quarantine batch | Ingestion Engineer |
| **Silver Transform** | DQ score < 95% | Quarantine + alert | Silver Engineer |
| **Gold Build** | dbt test failure | Block promotion | Analytics Engineer |
| **CDC Sync** | Lag > 5 min | Alert + auto-retry | CDC Engineer |

### 3.3 Quarantine Management

| Process | Description | SLA |
|---------|-------------|-----|
| **Auto-quarantine** | Critical DQ failures → silver_quarantine | Immediate |
| **Review Queue** | Daily review of quarantined records | 24h |
| **Reprocessing** | Fix + re-ingest via backfill DAG | 4h |
| **Disposition** | Accept/Reject/Transform | 48h |
| **Audit Trail** | Full lineage in quarantine table | Permanent |

---

## 4. Data Lifecycle Management

### 4.1 Retention Policies

| Data Category | Retention Period | Archive After | Delete After | Legal Basis |
|---------------|------------------|---------------|--------------|-------------|
| **Bronze Raw** | 90 days | 30 days | 1 year | Reproducibility |
| **Silver Clean** | 3 years | 1 year | 7 years | Analytics |
| **Gold Marts** | 7 years | 3 years | 10 years | BI/ML |
| **Audit Logs** | 7 years | 1 year | 10 years | Compliance |
| **Quarantine** | 90 days | 30 days | 1 year | Investigation |
| **CDC Offsets** | 7 days | N/A | 30 days | Recovery |
| **DBT Artifacts** | 30 days | 7 days | 90 days | Reproducibility |

### 4.2 Archival Process

| Step | Action | Tool | Frequency |
|------|--------|------|-----------|
| 1. Identify eligible data | Age-based query | SQL | Daily |
| 2. Export to archive | Parquet to cold storage | Python/DuckDB | Weekly |
| 3. Update metadata | Archive flag in catalog | dbt/Airflow | Weekly |
| 4. Verify integrity | Checksum validation | Custom | Weekly |
| 5. Update catalog | Archive location in catalog | dbt | Weekly |

### 4.3 Disposal Process

| Trigger | Action | Approval | Verification |
|---------|--------|----------|--------------|
| Retention expired | Move to deletion queue | Data Owner | Checksum |
| Legal hold lifted | Remove from legal hold | Legal | Audit log |
| Contract termination | Secure delete | Contracts | Certificate |

---

## 5. Access Control & Security

### 5.1 Role-Based Access Control (RBAC)

| Role | Bronze | Silver | Gold | Quarantine | Audit | Config |
|------|--------|--------|------|------------|-------|--------|
| **Data Engineer** | R/W | R/W | R/W | R | R | R/W |
| **Analytics Engineer** | R | R | R/W | - | R | R |
| **Data Analyst** | - | R | R | - | R | - |
| **Data Scientist** | - | R | R | - | R | - |
| **Clinical Analyst** | - | R | R | R | R | - |
| **Compliance Officer** | R | R | R | R | R | R |
| **Platform Admin** | R/W | R/W | R/W | R/W | R/W | R/W |
| **Service Account (Airflow)** | R/W | R/W | R/W | R | R/W | R |
| **Service Account (CDC)** | R/W | R | - | - | R | - |

### 5.2 Network Security

| Zone | CIDR | Access | Controls |
|------|------|--------|----------|
| **Private** | 10.0.1.0/24 | Internal services only | Default deny |
| **Databricks** | 10.0.2.0/24 | Databricks only | NSG + delegation |
| **Storage** | 10.0.3.0/24 | Service endpoints | Private endpoints |
| **Integration** | 10.0.4.0/24 | External APIs | NSG + firewall |

### 5.3 Encryption Standards

| State | Algorithm | Key Management |
|-------|-----------|----------------|
| **At Rest (ADLS)** | AES-256 | CMK in Key Vault (auto-rotation 90d) |
| **At Rest (PostgreSQL)** | AES-256 | TDE + CMK |
| **In Transit** | TLS 1.3 | ACME certs (auto-renewal) |
| **In Memory** | AES-256 | Application-level |

### 5.4 Secrets Management

| Secret Type | Storage | Rotation | Access |
|-------------|---------|----------|--------|
| DB Passwords | Azure Key Vault | 90 days | SP + RBAC |
| API Keys | Key Vault | 90 days | SP + RBAC |
| DBT Tokens | Key Vault | 90 days | CI/CD only |
| Kafka SASL | Key Vault | 90 days | Debezium SP |
| Certificates | Key Vault + ACME | Auto (30d) | Nginx/Ingress |

---

## 6. Privacy & Compliance

### 6.1 HIPAA Compliance

| Requirement | Implementation | Evidence |
|-------------|----------------|----------|
| **Access Control** | RBAC + MFA + audit logs | Azure AD + Azure Monitor |
| **Audit Controls** | Immutable audit log (7yr) | Azure Monitor + Log Analytics |
| **Integrity** | SHA-256 checksums + blockchain | Pipeline manifests |
| **Transmission Security** | TLS 1.3 everywhere | cert-manager + ACME |
| **Encryption** | AES-256 + CMK | Key Vault + HSM |
| **Breach Notification** | 72h automated alert | Azure Security Center |

### 6.2 GDPR Compliance

| Right | Implementation |
|-------|----------------|
| **Access** | Data Subject Request API (30d SLA) |
| **Rectification** | Quarantine → correct → reprocess | 
| **Erasure** | Anonymization pipeline (soft delete + hash) |
| **Portability** | Parquet export API (30d SLA) |
| **Restriction** | Processing restriction flag in quarantine |
| **Objection** | Opt-out flag in patient dimension |

### 6.3 Data Processing Agreements

| Party | Role | DPA Status | Review Cycle |
|-------|------|------------|--------------|
| **Azure (Processor)** | Infrastructure | Signed | Annual |
| **Databricks (Processor)** | Analytics | Signed | Annual |
| **Confluent (Processor)** | Streaming | Signed | Annual |
| **Airflow (Internal)** | Orchestration | Internal | N/A |

---

## 7. Metadata Management

### 7.1 Data Catalog

| Entity | Attributes | Update Frequency |
|--------|------------|------------------|
| **Tables** | Name, schema, owner, description, tags, lineage | On change |
| **Columns** | Name, type, description, constraints, PII tag | On change |
| **Lineage** | Source → Bronze → Silver → Gold | On DAG run |
| **Quality Rules** | Rule, threshold, owner, SLA | On change |
| **Access Policies** | Role, table, column, predicate | On change |

### 7.2 Metadata Standards

| Standard | Implementation |
|----------|----------------|
| **Naming** | snake_case tables, snake_case columns |
| **Descriptions** | Required for all tables/columns |
| **Tags** | `layer`, `domain`, `pii`, `sensitivity`, `retention` |
| **Ownership** | `owner` tag = team Slack channel |

---

## 8. Incident Response

### 8.1 Data Quality Incidents

| Severity | Definition | Response Time | Escalation |
|----------|------------|---------------|------------|
| **SEV-1** | Data loss / corruption | 15 min | Data Engineering Lead → VP Eng |
| **SEV-2** | Quality threshold breach | 1 hour | Data Engineering Lead |
| **SEV-3** | Minor quality degradation | 4 hours | Data Engineer |

### 8.2 Security Incidents

| Type | Response | Notification |
|------|----------|--------------|
| **Unauthorized Access** | Immediate revocation + audit | 15 min → Security Lead |
| **Data Exfiltration** | Containment + forensics | 30 min → CISO |
| **Injection Attack** | WAF block + patch | 1 hour → AppSec |

### 8.3 Communication Plan

| Audience | Channel | Frequency |
|----------|---------|-----------|
| **Engineering Team** | Slack #data-alerts | Real-time |
| **Stakeholders** | Email + Statuspage | Hourly during SEV-1 |
| **Executive** | Executive summary | Daily during SEV-1 |
| **Customers** | Statuspage + email | As needed |

---

## 9. Audit & Compliance

### 9.1 Audit Requirements

| Audit Type | Frequency | Scope | Retention |
|------------|-----------|-------|-----------|
| **Internal (Data Quality)** | Weekly | All pipelines | 2 years |
| **Internal (Security)** | Monthly | Access, encryption | 3 years |
| **External (SOC 2)** | Annual | All controls | 7 years |
| **External (HIPAA)** | Annual | PHI handling | 7 years |
| **External (GDPR)** | Annual | PII processing | 7 years |

### 9.2 Audit Evidence Package

| Artifact | Location | Generation |
|----------|----------|------------|
| **Pipeline Manifests** | ADLS `/audit/manifests/` | Every run |
| **DQ Reports** | ADLS `/reports/dq/` | Every run |
| **Access Logs** | Azure Monitor / Log Analytics | Continuous |
| **Schema Changes** | Git history + dbt docs | On merge |
| **Access Reviews** | Azure AD Access Reviews | Quarterly |

---

## 10. Change Management

### 10.1 Schema Evolution Policy

| Change Type | Approval | Migration | Rollback |
|-------------|----------|-----------|----------|
| **Add Column (nullable)** | Data Steward | Auto (dbt) | Auto |
| **Add Column (NOT NULL)** | Data Owner + Steward | Backfill + dbt | Manual |
| **Remove Column** | Data Owner + Steward | Deprecate (2 releases) | Manual |
| **Change Type** | Data Owner + Steward | Expand only | Manual |
| **Rename Column** | Data Owner + Steward | Alias + migrate | Manual |
| **New Table** | Data Steward | dbt run | Auto |

### 10.2 Deployment Gates

| Gate | Criteria | Blocker |
|------|----------|---------|
| **Code Review** | 2 approvals + CI pass | Required |
| **Schema Validation** | dbt compile + test pass | Required |
| **Data Quality** | DQ score ≥ 95% | Required |
| **Performance** | Benchmark ≤ baseline + 10% | Warning |
| **Security Scan** | Bandit + Trivy clean | Required |

---

## 11. Vendor Management

### 11.1 Critical Vendors

| Vendor | Service | Tier | Contract | Review |
|--------|---------|------|----------|--------|
| **Microsoft Azure** | Infrastructure | Tier 1 | EA | Annual |
| **Databricks** | Analytics | Tier 1 | MSA | Annual |
| **Confluent Cloud** | Kafka | Tier 1 | MSA | Annual |
| **GitHub** | Source Control | Tier 2 | Enterprise | Annual |

### 11.2 Vendor Risk Assessment

| Factor | Weight | Assessment |
|--------|--------|------------|
| **Financial Stability** | 20% | Annual review |
| **Security Posture** | 30% | SOC 2 Type II |
| **Compliance** | 25% | HIPAA, GDPR, SOC 2 |
| **SLA Performance** | 15% | Monthly review |
| **Exit Strategy** | 10% | Documented |

---

## 12. Training & Awareness

### 12.1 Required Training

| Role | Training | Frequency | Compliance |
|------|----------|-----------|------------|
| **All Engineers** | Secure Coding | Annual | 100% |
| **Data Engineers** | Data Quality + Privacy | Annual | 100% |
| **Clinical Analysts** | HIPAA + Clinical Data | Annual | 100% |
| **New Hires** | Onboarding (Security + Data) | 30 days | 100% |

### 12.2 Awareness Programs

| Program | Frequency | Audience |
|---------|-----------|----------|
| **Phishing Simulation** | Quarterly | All |
| **Data Privacy Day** | Annual | All |
| **Security Champions** | Monthly | Engineers |
| **Incident Retrospective** | Post-incident | Affected teams |

---

## 13. Continuous Improvement

### 13.1 KPIs & Metrics

| KPI | Target | Measurement |
|-----|--------|-------------|
| **Data Quality Score** | ≥ 98% | Daily |
| **Data Freshness** | ≤ 5 min | Continuous |
| **Incident MTTR** | < 30 min | Per incident |
| **Schema Change Lead Time** | < 2 days | Per change |
| **Access Review Completion** | 100% | Quarterly |
| **Training Compliance** | 100% | Annual |

### 13.2 Feedback Loops

| Loop | Frequency | Participants | Output |
|------|-----------|--------------|--------|
| **DQ Review** | Weekly | Stewards + Engineers | Action items |
| **Governance Council** | Monthly | Council | Policy updates |
| **Architecture Review** | Quarterly | Architects | Tech debt |
| **Vendor Review** | Semi-annual | Vendor Managers | Risk score |

---

## Appendix A: Glossary

| Term | Definition |
|------|------------|
| **Bronze** | Raw, immutable ingestion layer |
| **Silver** | Cleaned, validated, quarantine layer |
| **Gold** | Analytics-ready aggregated marts |
| **SCD Type 2** | Slowly Changing Dimension Type 2 (history tracking) |
| **CDC** | Change Data Capture |
| **DQ** | Data Quality |
| **PII** | Personally Identifiable Information |
| **PHI** | Protected Health Information |
| **SLA** | Service Level Agreement |
| **SCD** | Slowly Changing Dimension |

---

## Appendix B: Contacts

| Role | Name | Email | Slack |
|------|------|-------|-------|
| **Data Steward** | TBD | steward@healthguard.ai | @steward |
| **Data Owner (Clinical)** | TBD | clinical-owner@healthguard.ai | @clinical-owner |
| **Data Owner (Financial)** | TBD | financial-owner@healthguard.ai | @fin-owner |
| **Platform Engineer** | TBD | platform@healthguard.ai | @platform-eng |
| **Privacy Officer** | TBD | privacy@healthguard.ai | @privacy |
| **Security Lead** | TBD | security@healthguard.ai | @sec-lead |

---

*Document Version: 1.0 | Last Updated: 2026-12-14 | Classification: INTERNAL | Owner: Data Engineering*