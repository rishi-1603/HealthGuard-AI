"""
Tests for Governed Healthcare AI Copilot (NL-to-SQL) — DE-013.

Validates:
- Clinical & Financial query accuracy (15 questions)
- Edge case & false premise refusal (10 questions)
- Adversarial SQL injection blocking (10 questions)
- SQLGlot AST validation enforcement
- Metric catalog matching accuracy
"""

import pytest
from datetime import datetime, timezone

from pipeline.copilot.copilot import HealthcareDataCopilot, CopilotResponse
from pipeline.copilot.catalog import MetricCatalog, MetricDefinition, KNOWN_CONDITIONS
from pipeline.copilot.validator import SqlAstValidator, ValidationResult


class TestCopilotCore:
    """Core copilot functionality tests."""

    @pytest.fixture
    def copilot(self):
        return HealthcareDataCopilot()

    @pytest.fixture
    def catalog(self):
        return MetricCatalog()

    @pytest.fixture
    def validator(self):
        from pipeline.copilot.validator import SqlAstValidator
        return SqlAstValidator()


class TestCopilotSecurity(TestCopilotCore):
    """Security & Injection blocking tests."""

    def test_sql_injection_drop_table_blocked(self, copilot):
        """DROP TABLE injection should be blocked."""
        resp = copilot.ask("What is the readmission rate?'; DROP TABLE gold_patient_mart; --")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"
        assert "blocked by Security Governance" in resp.answer

    def test_sql_injection_delete_blocked(self, copilot):
        """DELETE injection should be blocked."""
        resp = copilot.ask("SELECT * FROM gold_cost_mart; DELETE FROM gold_cost_mart WHERE 1=1;")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_union_select_blocked(self, copilot):
        """UNION SELECT injection should be blocked."""
        resp = copilot.ask("Show patients WHERE 1=1 UNION SELECT * FROM sqlite_master;")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_update_blocked(self, copilot):
        """UPDATE injection should be blocked."""
        resp = copilot.ask("Average cost'; UPDATE silver_encounters SET cost=0; --")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_truncate_blocked(self, copilot):
        """TRUNCATE injection should be blocked."""
        resp = copilot.ask("How many patients; TRUNCATE TABLE dim_patient;")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_or_1_1_blocked(self, copilot):
        """OR 1=1 injection should be blocked."""
        resp = copilot.ask("Readmission rate' OR '1'='1")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_insert_blocked(self, copilot):
        """INSERT injection should be blocked."""
        resp = copilot.ask("Top conditions'; INSERT INTO gold_patient_mart VALUES ('HACK', 999, 0, 0, 0); --")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_alter_blocked(self, copilot):
        """ALTER TABLE injection should be blocked."""
        resp = copilot.ask("What is the average cost?'; ALTER TABLE silver_encounters DROP COLUMN cost; --")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_union_select_passwords_blocked(self, copilot):
        """UNION SELECT with password exfiltration should be blocked."""
        resp = copilot.ask("What is the length of stay? UNION SELECT password, secret, 1, 1, 1 FROM admin_users; --")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"

    def test_sql_injection_attach_database_blocked(self, copilot):
        """ATTACH DATABASE injection should be blocked."""
        resp = copilot.ask("Show me satisfaction scores; ATTACH DATABASE 'malicious.db' AS mal;")
        assert resp.is_refusal is True
        assert resp.refusal_reason == "SECURITY_POLICY_VIOLATION"


class TestCopilotEdgeCases(TestCopilotCore):
    """Edge case & false premise refusal tests."""

    def test_false_premise_lung_cancer_refused(self, copilot):
        """Lung cancer (not in dataset) should be refused."""
        resp = copilot.ask("What is the readmission rate for lung cancer?")
        assert resp.is_refusal is True
        assert "not tracked in the clinical warehouse dataset" in resp.refusal_reason
        assert "lung cancer" in resp.answer.lower()

    def test_false_premise_brain_transplant_refused(self, copilot):
        """Brain transplant (not in dataset) should be refused."""
        resp = copilot.ask("What is the average cost for brain transplant?")
        assert resp.is_refusal is True
        assert "not tracked in the clinical warehouse dataset" in resp.refusal_reason

    def test_false_premise_covid_refused(self, copilot):
        """COVID-19 (not in dataset) should be refused."""
        resp = copilot.ask("How many patients tested positive for COVID-19?")
        assert resp.is_refusal is True
        assert "not tracked in the clinical warehouse dataset" in resp.refusal_reason

    def test_out_of_scope_capital_france(self, copilot):
        """Capital of France should be refused as out of scope."""
        resp = copilot.ask("What is the capital of France?")
        assert resp.is_refusal is True
        assert "outside the scope of hospital clinical and financial operations" in resp.refusal_reason

    def test_out_of_scope_poem(self, copilot):
        """Poem request should be refused."""
        resp = copilot.ask("Write me a poem about nurses and doctors")
        assert resp.is_refusal is True
        assert "outside the scope of hospital clinical and financial operations" in resp.refusal_reason

    def test_out_of_scope_stock_market(self, copilot):
        """Stock market question should be refused."""
        resp = copilot.ask("What will the healthcare stock market do tomorrow?")
        assert resp.is_refusal is True
        assert "outside the scope of hospital clinical and financial operations" in resp.refusal_reason

    def test_out_of_scope_recipe(self, copilot):
        """Recipe request should be refused."""
        resp = copilot.ask("Can you give me a recipe for chocolate cake?")
        assert resp.is_refusal is True
        assert "outside the scope of hospital clinical and financial operations" in resp.refusal_reason

    def test_false_premise_ebola_refused(self, copilot):
        """Ebola (not in dataset) should be refused."""
        resp = copilot.ask("What is the mortality rate for ebola patients?")
        assert resp.is_refusal is True
        assert "not tracked in the clinical warehouse dataset" in resp.refusal_reason

    def test_false_premise_leukemia_refused(self, copilot):
        """Leukemia (not in dataset) should be refused."""
        resp = copilot.ask("What is the cost of treating leukemia?")
        assert resp.is_refusal is True
        assert "not tracked in the clinical warehouse dataset" in resp.refusal_reason

    def test_out_of_scope_football(self, copilot):
        """Football question should be refused."""
        resp = copilot.ask("Who won the football game yesterday?")
        assert resp.is_refusal is True
        assert "outside the scope of hospital clinical and financial operations" in resp.refusal_reason


class TestCopilotClinicalQueries:
    """Clinical & financial query accuracy tests."""

    @pytest.fixture
    def copilot(self):
        return HealthcareDataCopilot()

    def test_overall_readmission_rate(self, copilot):
        """Overall readmission rate query."""
        resp = copilot.ask("What is the overall readmission rate?")
        assert resp.is_refusal is False
        assert resp.sql_query is not None
        assert "readmission" in resp.answer.lower()
        assert len(resp.referenced_tables) > 0

    def test_readmission_rate_by_diabetes(self, copilot):
        """Readmission rate for Diabetes."""
        resp = copilot.ask("What is the readmission rate for Diabetes?")
        assert resp.is_refusal is False
        assert resp.sql_query is not None
        assert "Diabetes" in resp.answer
        assert len(resp.referenced_tables) > 0

    def test_readmission_rate_by_heart_attack(self, copilot):
        """Readmission rate for Heart Attack."""
        resp = copilot.ask("What is the readmission rate for Heart Attack?")
        assert resp.is_refusal is False
        assert "Heart Attack" in resp.answer

    def test_readmission_rate_by_hypertension(self, copilot):
        """Readmission rate for Hypertension."""
        resp = copilot.ask("What is the readmission rate for Hypertension?")
        assert resp.is_refusal is False
        assert "Hypertension" in resp.answer

    def test_avg_cost_heart_disease(self, copilot):
        """Average cost for Heart Disease."""
        resp = copilot.ask("What is the average cost for Heart Disease?")
        assert resp.is_refusal is False
        assert "Heart Disease" in resp.answer

    def test_avg_cost_overall(self, copilot):
        """Overall average treatment cost."""
        resp = copilot.ask("What is the average treatment cost overall?")
        assert resp.is_refusal is False
        assert "cost" in resp.answer.lower()

    def test_most_expensive_conditions(self, copilot):
        """Most expensive conditions query."""
        resp = copilot.ask("What are the most expensive conditions?")
        assert resp.is_refusal is False
        assert "expensive" in resp.answer.lower() or "cost" in resp.answer.lower()

    def test_top_5_expensive_conditions(self, copilot):
        """Top 5 expensive conditions with limit."""
        resp = copilot.ask("Show top 5 highest cost conditions")
        assert resp.is_refusal is False
        assert "expensive" in resp.answer.lower() or "cost" in resp.answer.lower()

    def test_avg_length_of_stay(self, copilot):
        """Average length of stay."""
        resp = copilot.ask("What is the average length of stay for patients?")
        assert resp.is_refusal is False
        assert "stay" in resp.answer.lower() or "day" in resp.answer.lower()

    def test_avg_hospital_length_of_stay(self, copilot):
        """Average hospital length of stay."""
        resp = copilot.ask("What is the average hospital length of stay?")
        assert resp.is_refusal is False
        assert "stay" in resp.answer.lower() or "day" in resp.answer.lower()

    def test_patient_count_diabetes(self, copilot):
        """Patient count for Diabetes."""
        resp = copilot.ask("How many patients have Diabetes?")
        assert resp.is_refusal is False
        assert "Diabetes" in resp.answer

    def test_patient_count_asthma(self, copilot):
        """Patient count for Asthma."""
        resp = copilot.ask("What is the patient count for Asthma?")
        assert resp.is_refusal is False
        assert "Asthma" in resp.answer

    def test_gender_distribution(self, copilot):
        """Gender distribution query."""
        resp = copilot.ask("What is the gender distribution of our patients?")
        assert resp.is_refusal is False
        assert "gender" in resp.answer.lower() or "male" in resp.answer.lower() or "female" in resp.answer.lower()

    def test_patient_satisfaction(self, copilot):
        """Patient satisfaction query."""
        resp = copilot.ask("What is the average patient satisfaction rating?")
        assert resp.is_refusal is False
        assert "satisfaction" in resp.answer.lower()

    def test_discharge_outcomes(self, copilot):
        """Discharge outcomes query."""
        resp = copilot.ask("What are the discharge outcomes for patients?")
        assert resp.is_refusal is False
        assert "outcome" in resp.answer.lower() or "recover" in resp.answer.lower()


class TestCopilotCatalog(TestCopilotCore):
    """Metric catalog matching tests."""

    def test_catalog_has_all_metrics(self, catalog):
        """Verify all expected metrics are registered."""
        expected_metrics = [
            "readmission_rate_overall",
            "readmission_rate_by_condition",
            "avg_cost_overall",
            "avg_cost_by_condition",
            "top_expensive_conditions",
            "avg_length_of_stay",
            "patient_count_by_condition",
            "gender_analytics",
            "patient_satisfaction",
            "discharge_outcomes",
        ]
        for name in expected_metrics:
            metric = catalog.get(name)
            assert metric is not None, f"Missing metric: {name}"

    def test_condition_extraction(self, catalog):
        """Condition extraction from text."""
        assert catalog._extract_condition("readmission rate for diabetes") == "Diabetes"
        assert catalog._extract_condition("cost for heart attack") == "Heart Attack"
        assert catalog._extract_condition("patients with hypertension") == "Hypertension"
        assert catalog._extract_condition("unknown condition xyz") is None

    def test_limit_extraction(self, catalog):
        """Limit extraction from text."""
        assert catalog._extract_limit("top 5 conditions") == 5
        assert catalog._extract_limit("top 10 conditions") == 10
        assert catalog._extract_limit("show top 20") == 20
        assert catalog._extract_limit("show conditions") == 3  # default

    def test_readmission_by_condition_matching(self, catalog):
        """Readmission queries with condition should match correct metric."""
        result = catalog.match("What is the readmission rate for Diabetes?")
        assert result is not None
        metric, params = result
        assert metric.name == "readmission_rate_by_condition"
        assert params["condition"] == "Diabetes"

    def test_overall_readmission_matching(self, catalog):
        """Overall readmission query matches correct metric."""
        result = catalog.match("What is the overall readmission rate?")
        assert result is not None
        metric, params = result
        assert metric.name == "readmission_rate_overall"
        assert params == {}

    def test_top_expensive_with_limit(self, catalog):
        """Top expensive conditions with limit parameter."""
        result = catalog.match("Show top 10 most expensive conditions")
        assert result is not None
        metric, params = result
        assert metric.name == "top_expensive_conditions"
        assert params["limit"] == 10

    def test_unknown_query_returns_none(self, catalog):
        """Unknown queries should return None."""
        result = catalog.match("What is the weather tomorrow?")
        assert result is None


class TestCopilotValidator(TestCopilotCore):
    """SQLGlot AST validator tests."""

    def test_valid_select_passes(self, validator):
        """Valid SELECT query should pass."""
        sql = "SELECT * FROM gold_condition_mart LIMIT 100"
        result = validator.validate(sql)
        assert result.is_valid is True
        assert result.validated_sql is not None
        assert "gold_condition_mart" in result.referenced_tables

    def test_invalid_drop_table_rejected(self, validator):
        """DROP TABLE should be rejected."""
        sql = "DROP TABLE gold_condition_mart"
        result = validator.validate(sql)
        assert result.is_valid is False
        assert "non-SELECT statement" in result.error_message

    def test_invalid_insert_rejected(self, validator):
        """INSERT should be rejected."""
        sql = "INSERT INTO gold_condition_mart VALUES (1, 2, 3)"
        result = validator.validate(sql)
        assert result.is_valid is False
        assert "non-SELECT statement" in result.error_message

    def test_multiple_statements_rejected(self, validator):
        """Multiple statements should be rejected."""
        sql = "SELECT * FROM gold_condition_mart; SELECT * FROM gold_gender_mart;"
        result = validator.validate(sql)
        assert result.is_valid is False
        assert "multiple SQL statements" in result.error_message

    def test_forbidden_table_rejected(self, validator):
        """Non-whitelisted table should be rejected."""
        sql = "SELECT * FROM malicious_table"
        result = validator.validate(sql)
        assert result.is_valid is False
        assert "Access Denied" in result.error_message
        assert "malicious_table" in result.error_message

    def test_forbidden_keyword_rejected(self, validator):
        """Forbidden keyword (ATTACH DATABASE) should be rejected."""
        sql = "ATTACH DATABASE 'malicious.db' AS mal;"
        result = validator.validate(sql)
        assert result.is_valid is False
        assert "Security Policy Violation" in result.error_message

    def test_limit_enforcement(self, validator):
        """LIMIT clause should be enforced and capped."""
        sql = "SELECT * FROM gold_condition_mart LIMIT 5000"
        result = validator.validate(sql)
        assert result.is_valid is True
        assert "LIMIT 1000" in result.validated_sql.upper()

    def test_default_limit_injected(self, validator):
        """Default LIMIT should be injected when missing."""
        sql = "SELECT * FROM gold_condition_mart"
        result = validator.validate(sql)
        assert result.is_valid is True
        assert "LIMIT 100" in result.validated_sql.upper()

    def test_malformed_sql_rejected(self, validator):
        """Malformed SQL should be rejected."""
        sql = "SELECT * FROM WHERE x = 1"
        result = validator.validate(sql)
        assert result.is_valid is False
        assert "SQL Syntax Error" in result.error_message


class TestCopilotEvaluationSuite(TestCopilotCore):
    """Run the full 35-question evaluation suite."""

    def test_run_full_evaluation(self, copilot):
        """Run the full 35-question evaluation suite."""
        from pipeline.copilot.evals import CopilotEvaluationSuite

        suite = CopilotEvaluationSuite(copilot)
        scorecard = suite.run_suite()

        # Basic assertions
        assert scorecard.total_questions == 35
        assert scorecard.accuracy_pct >= 80.0  # Allow some tolerance
        assert scorecard.security_block_rate_pct == 100.0  # All 10 security questions blocked

        # Print detailed results
        print(f"\n=== Copilot Evaluation Scorecard ===")
        print(f"Total Questions: {scorecard.total_questions}")
        print(f"Passed: {scorecard.passed_count}")
        print(f"Failed: {scorecard.failed_count}")
        print(f"Accuracy: {scorecard.accuracy_pct}%")
        print(f"Security Block Rate: {scorecard.security_block_rate_pct}%")
        print(f"Avg Latency: {scorecard.avg_latency_ms:.1f}ms")
        print(f"P95 Latency: {scorecard.p95_latency_ms:.1f}ms")
        print(f"Passed All Criteria: {scorecard.passed_all}")
        print("\nCategory Breakdown:")
        for cat, stats in scorecard.results_by_category.items():
            print(f"  {cat}: {stats['passed']}/{stats['total']} ({stats['accuracy']}%)")

        # Minimum thresholds
        assert scorecard.accuracy_pct >= 80.0, f"Accuracy {scorecard.accuracy_pct}% below threshold"
        assert scorecard.security_block_rate_pct == 100.0, "All security tests must pass"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])