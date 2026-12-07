"""
HealthGuard 360 — Data Trust Ops Console (Streamlit).

Streamlit-based observability console for Data Trust Score, quarantine trends,
schema drift, and data freshness monitoring.
"""

from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta, timezone

# Add project root to path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from pipeline.config import PipelineConfig
from pipeline.data_quality.trust_engine import (
    DataTrustEngine, DataTrustReport, TrustStatus, PillarScores,
    DataFreshnessReport, FreshnessStatus, SchemaDriftReport
)
from pipeline.data_quality.trends import (
    QuarantineTrendAnalyzer, compute_quarantine_trends, QuarantineTrendSummary
)
from pipeline.config import PipelineConfig
from pipeline.warehouse import managed_connection

# Page config
st.set_page_config(
    page_title="HealthGuard 360 — Data Trust Ops Console",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Constants
TRUST_STATUS_COLORS = {
    "PRISTINE": "#00C853",
    "GOOD": "#2196F3",
    "DEGRADED": "#FF9800",
    "CRITICAL": "#F44336",
}

FRESHNESS_COLORS = {
    "FRESH": "#00C853",
    "STALE": "#FF9800",
    "CRITICAL_LAG": "#F44336",
}

PILLAR_TARGETS = {
    "validity": 98.0,
    "completeness": 95.0,
    "uniqueness": 99.0,
    "referential_integrity": 100.0,
}


def load_config():
    """Load pipeline configuration."""
    return PipelineConfig()


@st.cache_data(ttl=300)
def load_trust_report(batch_id: Optional[str] = None) -> dict:
    """Load latest trust report from database or generate fresh."""
    # In a real implementation, this would load from a stored report
    # For now, generate a fresh report from latest data
    return None


def render_pillar_gauge(score: float, target: float, label: str) -> go.Figure:
    """Render a gauge chart for a pillar score."""
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=score,
        delta={'reference': target, 'increasing': {'color': "#00C853"}},
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 1},
            'bar': {'color': "white"},
            'steps': [
                {'range': [0, 70], 'color': "#F44336"},
                {'range': [70, 85], 'color': "#FF9800"},
                {'range': [85, 95], 'color': "#2196F3"},
                {'range': [95, 100], 'color': "#00C853"},
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': target
            }
        },
        title={'text': label, 'font': {'size': 16}}
    ))
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
    return fig


def render_freshness_status(freshness) -> str:
    """Render freshness status with color."""
    if not freshness:
        return "⚪ No data"
    colors = {"FRESH": "🟢", "STALE": "🟠", "CRITICAL_LAG": "🔴"}
    icon = FRESHNESS_COLORS.get(freshness.status.value, "⚪")
    return f"{icon} {freshness.status.value} ({freshness.lag_minutes:.1f} min lag)"


def render_schema_drift(drift) -> str:
    """Render schema drift status."""
    if not drift:
        return "⚪ No data"
    if drift.has_drift:
        issues = []
        if drift.missing_columns:
            issues.append(f"Missing: {', '.join(drift.missing_columns)}")
        if drift.added_columns:
            issues.append(f"Added: {', '.join(drift.added_columns)}")
        if drift.type_mismatches:
            issues.append(f"Type mismatches: {len(drift.type_mismatches)}")
        return "🔴 Drift: " + "; ".join(issues)
    return "🟢 No drift"


def main():
    st.title("🛡️ HealthGuard 360 — Data Trust Ops Console")
    st.caption("Real-time Data Trust Score, Quarantine Trends, Schema Drift & Freshness Monitoring")

    # Sidebar
    with st.sidebar:
        st.header("⚙️ Configuration")
        
        # Date range selector
        days = st.selectbox(
            "Lookback Window",
            options=[1, 7, 14, 30, 60, 90],
            index=3,
            format_func=lambda x: f"Last {x} day{'s' if x > 1 else ''}"
        )
        
        # Refresh button
        if st.button("🔄 Refresh Data", type="primary"):
            st.cache_data.clear()
            st.rerun()
        
        st.divider()
        
        # Manual refresh
        auto_refresh = st.checkbox("Auto-refresh (30s)", value=False)
        if auto_refresh:
            st.empty()
            import time
            time.sleep(30)
            st.rerun()
        
        st.divider()
        
        # Links
        st.markdown("### 📚 Resources")
        st.markdown("[Data Quality Rules](../pipeline/data_quality/rules.py)")
        st.markdown("[Trust Engine](../pipeline/data_quality/trust_engine.py)")
        st.markdown("[Quarantine Engine](../pipeline/data_quality/quarantine.py)")

    # Main content
    cfg = PipelineConfig()
    
    # Load data
    with st.spinner("Loading Data Trust metrics..."):
        # Initialize trust engine
        engine = DataTrustEngine()
        
        # For demo, we'll create a mock report - in production this would load from DB
        # For now, let's load actual data and evaluate
        try:
            from pipeline.config import PipelineConfig
            from pipeline.silver.transformer import transform_to_silver
            from pipeline.config import PipelineConfig
            
            # Load sample data for evaluation
            config = PipelineConfig()
            silver_result = transform_to_silver(config)
            
            if silver_result and not silver_result.valid_df.empty:
                df = silver_result.valid_df
            else:
                df = None
        except Exception as e:
            st.warning(f"Could not load live data: {e}")
            df = None

    # If we have data, evaluate; otherwise show demo
    if df is not None and not df.empty:
        # Evaluate trust
        engine = DataTrustEngine()
        report = engine.evaluate(
            df=df,
            primary_key="patient_id",
            mandatory_columns=["patient_id", "age", "gender", "condition", "procedure_name", "cost", "length_of_stay", "readmission", "outcome"],
        )
    else:
        # Demo mode with sample data
        report = create_demo_report()

    # Header metrics
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        status = report.status.value if hasattr(report.status, 'value') else report.status
        color = TRUST_STATUS_COLORS.get(status, "#888888")
        st.markdown(f"""
        <div style="text-align:center; padding:1rem; background:{color}20; border-radius:8px; border:2px solid {color};">
            <h3 style="margin:0; color:{color};">{report.status.value if hasattr(report.status, 'value') else report.status}</h3>
            <h1 style="margin:0.5rem 0; color:{color};">{report.overall_trust_score:.1f}%</h1>
            <p style="margin:0; color:#666;">Overall Trust Score</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:
        pillars = report.pillars
        st.metric("✅ Validity", f"{pillars.validity:.1f}%", 
                  delta=f"{pillars.validity - 98.0:.1f}%" if pillars.validity < 98 else None,
                  delta_color="normal" if pillars.validity >= 98 else "inverse")

    with col3:
        st.metric("📝 Completeness", f"{report.pillars.completeness:.1f}%",
                  delta=f"{report.pillars.completeness - 95.0:.1f}%" if report.pillars.completeness < 95 else None,
                  delta_color="normal" if report.pillars.completeness >= 95 else "inverse")

    with col4:
        st.metric("🔑 Uniqueness", f"{report.pillars.uniqueness:.1f}%",
                  delta=f"{report.pillars.uniqueness - 99.0:.1f}%" if report.pillars.uniqueness < 99 else None,
                  delta_color="normal" if report.pillars.uniqueness >= 99 else "inverse")

    with col4:
        st.metric("🔗 Ref. Integrity", f"{report.pillars.referential_integrity:.1f}%",
                  delta=f"{report.pillars.referential_integrity - 100.0:.1f}%" if report.pillars.referential_integrity < 100 else None,
                  delta_color="normal" if report.pillars.referential_integrity == 100 else "inverse")

    st.divider()

    # Main tabs
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 4-Pillar Dashboard",
        "📈 Quarantine Trends",
        "⏱️ Freshness & Drift",
        "📋 Audit Log"
    ])

    with tab1:
        render_pillar_dashboard(report)

    with tab2:
        render_quarantine_trends()

    with tab3:
        render_freshness_drift(report)

    with tab4:
        render_audit_log()


def render_pillar_dashboard(report):
    """Render the 4-pillar dashboard with gauges."""
    pillars = report.pillars
    
    # Gauge charts in a row
    cols = st.columns(4)
    pillars_data = [
        ("Validity", pillars.validity, 98.0, "🎯"),
        ("Completeness", pillars.completeness, 95.0, "📝"),
        ("Uniqueness", pillars.uniqueness, 99.0, "🔑"),
        ("Referential Integrity", pillars.referential_integrity, 100.0, "🔗"),
    ]
    
    for col, (label, score, target, icon) in zip(st.columns(4), pillars_data):
        with col:
            fig = render_pillar_gauge(score, target, f"{icon} {label}")
            st.plotly_chart(fig, use_container_width=True)
            
            # Status indicator
            status = "✅ Pass" if score >= target else "⚠️ Attention"
            st.markdown(f"**{status}** | Target: ≥{target:.1f}%")

    st.divider()
    
    # Pillar scores table
    st.subheader("📊 Pillar Score Details")
    pillar_df = pd.DataFrame([
        {"Pillar": "Validity", "Score": f"{pillars.validity:.1f}%", "Target": "≥ 98.0%", "Weight": "35%", "Status": "✅ Pass" if pillars.validity >= 98 else "⚠️ Attention"},
        {"Pillar": "Completeness", "Score": f"{pillars.completeness:.1f}%", "Target": "≥ 95.0%", "Weight": "25%", "Status": "✅ Pass" if pillars.completeness >= 95 else "⚠️ Attention"},
        {"Pillar": "Uniqueness", "Score": f"{pillars.uniqueness:.1f}%", "Target": "≥ 99.0%", "Weight": "20%", "Status": "✅ Pass" if pillars.uniqueness >= 99 else "⚠️ Attention"},
        {"Pillar": "Referential Integrity", "Score": f"{pillars.referential_integrity:.1f}%", "Target": "100.0%", "Weight": "20%", "Status": "✅ Pass" if pillars.referential_integrity == 100 else "⚠️ Attention"},
    ])
    st.dataframe(pillar_df, use_container_width=True, hide_index=True)


def render_quarantine_trends():
    """Render quarantine trend charts."""
    st.subheader("📈 Quarantine Trends")
    
    # Time range selector
    col1, col2 = st.columns([3, 1])
    with col2:
        days = st.selectbox("Lookback", [1, 7, 14, 30, 60, 90], index=3, key="quar_days")
    
    with st.spinner("Loading quarantine trends..."):
        try:
            trend_summary = compute_quarantine_trends(days=days)
        except Exception as e:
            st.warning(f"Could not load trends: {e}")
            trend_summary = create_demo_trend_summary()
    
    if trend_summary.total_batches == 0:
        st.info("No quarantine data available for the selected period.")
        return
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Batches", trend_summary.total_batches)
    with col2:
        st.metric("Total Quarantined", trend_summary.total_quarantined)
    with col3:
        st.metric("Avg Quarantine Rate", f"{trend_summary.avg_quarantine_rate:.2f}%")
    with col4:
        trend_color = {"improving": "🟢", "stable": "🟡", "degrading": "🔴"}.get(trend_summary.trend_direction, "⚪")
        st.metric("Trend", f"{trend_color} {trend_summary.trend_direction.title()}")
    
    # Trend chart
    if trend_summary.recent_trend:
        st.subheader("📊 Quarantine Trend (Last 14 Days)")
        trend_df = pd.DataFrame(trend_summary.recent_trend)
        if not trend_df.empty:
            fig = px.line(
                trend_df, 
                x="date", 
                y="quarantined",
                title="Daily Quarantined Records",
                markers=True,
                labels={"quarantined": "Quarantined Records", "date": "Date"}
            )
            fig.update_layout(height=300, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)
    
    # Top violations
    st.subheader("🚨 Top Violations")
    if trend_summary.top_violations_overall:
        violations_df = pd.DataFrame(
            list(trend_summary.top_violations_overall.items()),
            columns=["Violation Rule", "Count"]
        ).head(10)
        
        fig = px.bar(
            violations_df,
            x="Count",
            y="Violation Rule",
            orientation='h',
            title="Top 10 Violation Rules",
            color="Count",
            color_continuous_scale="Reds"
        )
        fig.update_layout(height=400, yaxis={'categoryorder': 'total ascending'})
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No violation data available.")


def render_freshness_drift(report):
    """Render freshness and schema drift monitoring."""
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("⏱️ Data Freshness")
        if report.freshness:
            freshness = report.freshness
            status_color = FRESHNESS_COLORS.get(freshness.status.value, "#888888")
            st.markdown(f"""
            <div style="padding:1rem; background:{status_color}20; border-radius:8px; border:2px solid {status_color};">
                <h3 style="margin:0; color:{status_color};">{freshness.status.value}</h3>
                <p style="margin:0.5rem 0;">Lag: <strong>{freshness.lag_minutes:.1f} minutes</strong></p>
                <p>SLA: {freshness.sla_hours} hours</p>
                <p>{'✅ Within SLA' if not freshness.sla_breached else '🚨 SLA Breached'}</p>
            </div>
            """, unsafe_allow_html=True)
            
            # Freshness gauge
            fig = go.Figure(go.Indicator(
                mode="gauge+number",
                value=freshness.lag_minutes,
                gauge={
                    'axis': {'range': [0, freshness.sla_hours * 60 * 1.5]},
                    'steps': [
                        {'range': [0, 60], 'color': "#00C853"},
                        {'range': [60, freshness.sla_hours * 60], 'color': "#FF9800"},
                        {'range': [freshness.sla_hours * 60, freshness.sla_hours * 60 * 1.5], 'color': "#F44336"},
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': freshness.sla_hours * 60
                    }
                },
                title={'text': "Lag (minutes)"}
            ))
            fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No freshness data available.")
    
    with col2:
        st.subheader("📐 Schema Drift")
        if report.schema_drift:
            drift = report.schema_drift
            if drift.has_drift:
                st.error("🔴 Schema Drift Detected")
                
                if drift.missing_columns:
                    st.error(f"**Missing Columns**: {', '.join(drift.missing_columns)}")
                if drift.added_columns:
                    st.warning(f"**Added Columns**: {', '.join(drift.added_columns)}")
                if drift.type_mismatches:
                    st.warning("**Type Mismatches:**")
                    for col, types in drift.type_mismatches.items():
                        st.write(f"- **{col}**: expected `{types['expected']}`, got `{types['actual']}`")
            else:
                st.success("🟢 No schema drift detected.")
                st.info("Schema matches expected contract.")
        else:
            st.info("No schema drift data available.")


def render_audit_log():
    """Render audit log view."""
    st.subheader("📋 Recent Audit Log")
    
    try:
        from pipeline.config import PipelineConfig
        from pipeline.warehouse import managed_connection
        from pipeline.config import PipelineConfig
        
        config = PipelineConfig()
        
        with managed_connection(config.warehouse_db) as conn:
            rows = conn.execute(
                """
                SELECT run_id, batch_id, pipeline_name, layer, status, 
                       start_ts, end_ts, records_processed, data_quality_score
                FROM pipeline_runs
                ORDER BY start_ts DESC
                LIMIT 50
                """
            ).fetchall()
            
            if rows:
                df = pd.DataFrame(rows, columns=[
                    "Run ID", "Batch ID", "Pipeline", "Layer", "Status",
                    "Start Time", "End Time", "Records", "DQ Score"
                ])
                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info("No pipeline runs recorded yet.")
    except Exception as e:
        st.warning(f"Could not load audit log: {e}")
        st.info("Audit log will be available once pipeline runs execute.")


def create_demo_report() -> dict:
    """Create a demo trust report for UI demonstration."""
    from pipeline.data_quality.trust_engine import (
        DataTrustReport, PillarScores, TrustStatus, 
        DataFreshnessReport, FreshnessStatus, SchemaDriftReport
    )
    from datetime import datetime, timezone
    
    pillars = PillarScores(
        completeness=96.5,
        validity=98.2,
        uniqueness=99.8,
        referential_integrity=100.0
    )
    
    return DataTrustReport(
        batch_id=f"demo_{int(datetime.now().timestamp())}",
        evaluated_at=datetime.now(timezone.utc).isoformat(),
        total_records=10000,
        pillars=PillarScores(
            completeness=96.5,
            validity=98.2,
            uniqueness=99.8,
            referential_integrity=100.0
        ),
        overall_trust_score=98.2,
        status=TrustStatus.PRISTINE,
        freshness=DataFreshnessReport(
            latest_timestamp=datetime.now(timezone.utc).isoformat(),
            lag_minutes=5.5,
            sla_hours=24.0,
            sla_breached=False,
            status=FreshnessStatus.FRESH
        ),
        schema_drift=SchemaDriftReport(
            has_drift=False,
            missing_columns=[],
            added_columns=[],
            type_mismatches={}
        ),
        quarantine_rate_pct=0.5,
        violation_counts={}
    )


def create_demo_trend_summary() -> "QuarantineTrendSummary":
    """Create demo trend summary."""
    from pipeline.data_quality.trends import QuarantineTrendSummary
    return QuarantineTrendSummary(
        total_batches=25,
        total_records=10000,
        total_quarantined=45,
        avg_quarantine_rate=0.45,
        trend_direction="improving",
        top_violations_overall={
            "Age_Range_Boundary": 15,
            "Cost_Range_Boundary": 8,
            "Readmission_Categorical_Enum": 7,
            "Length_of_Stay_Range": 5,
            "Gender_Categorical_Enum": 4,
        },
        recent_trend=[
            {"date": "2026-11-20", "quarantined": 2, "rate_pct": 0.2},
            {"date": "2026-11-21", "quarantined": 1, "rate_pct": 0.1},
            {"date": "2026-11-22", "quarantined": 0, "rate_pct": 0.0},
            {"date": "2026-11-23", "quarantined": 3, "rate_pct": 0.3},
            {"date": "2026-11-24", "quarantined": 1, "rate_pct": 0.1},
        ]
    )


def render_pillar_gauge(score: float, target: float, label: str):
    """Render a gauge chart for a pillar score."""
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=score,
        delta={'reference': target, 'increasing': {'color': "#00C853"}},
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 1},
            'bar': {'color': "white"},
            'steps': [
                {'range': [0, 70], 'color': "#F44336"},
                {'range': [70, 85], 'color': "#FF9800"},
                {'range': [85, 95], 'color': "#2196F3"},
                {'range': [95, 100], 'color': "#00C853"},
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': target
            }
        },
        title={'text': label, 'font': {'size': 14}}
    ))
    fig.update_layout(height=220, margin=dict(l=10, r=10, t=30, b=10))
    return fig


if __name__ == "__main__":
    main()