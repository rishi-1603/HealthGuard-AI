"""
Quarantine trend analysis and monitoring for the Data Trust Ops Console.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import pandas as pd
import numpy as np

from pipeline.data_quality.quarantine import QuarantineBatchResult
from pipeline.config import PipelineConfig
from pipeline.warehouse import managed_connection


@dataclass(frozen=True)
class QuarantineTrendPoint:
    """Single point in quarantine trend timeline."""
    batch_id: str
    timestamp: datetime
    total_records: int
    quarantined_count: int
    quarantine_rate_pct: float
    top_violations: Dict[str, int]


@dataclass(frozen=True)
class QuarantineTrendSummary:
    """Aggregated quarantine trend summary."""
    total_batches: int
    total_records: int
    total_quarantined: int
    avg_quarantine_rate: float
    trend_direction: str  # 'improving', 'stable', 'degrading'
    top_violations_overall: Dict[str, int]
    recent_trend: List[Dict[str, Any]]


class QuarantineTrendAnalyzer:
    """Analyzes quarantine trends across micro-batches for observability."""
    
    def __init__(self, cfg: Optional[PipelineConfig] = None):
        self.cfg = cfg or PipelineConfig()
    
    def load_quarantine_history(self, days: int = 30) -> List[Dict[str, Any]]:
        """Load quarantine records from the last N days."""
        with managed_connection(self.cfg.warehouse_db) as conn:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            cutoff_ts = cutoff.isoformat()
            
            rows = conn.execute(
                """
                SELECT quarantined_at, patient_id, quarantine_reason, severity
                FROM silver_quarantine
                WHERE quarantined_at >= ?
                ORDER BY quarantined_at
                """,
                (cutoff_ts,)
            ).fetchall()
            
            return [
                {
                    "quarantined_at": row[0],
                    "patient_id": row[1],
                    "quarantine_reason": row[2],
                    "severity": row[3],
                }
                for row in rows
            ]
    
    def compute_daily_trends(self, days: int = 30) -> List[QuarantineTrendPoint]:
        """Compute daily quarantine trend points."""
        records = self.load_quarantine_history(days)
        if not records:
            return []
        
        df = pd.DataFrame(records)
        df['timestamp'] = pd.to_datetime(df['quarantined_at'])
        df['date'] = df['timestamp'].dt.date
        
        daily_stats = []
        for date, group in df.groupby('date'):
            total_quarantined = len(group)
            # Extract violation counts
            violation_counts = {}
            for reason in group['quarantine_reason']:
                for part in reason.split('; '):
                    rule = part.split(':')[0] if ':' in part else part
                    violation_counts[rule] = violation_counts.get(rule, 0) + 1
            
            daily_stats.append(QuarantineTrendPoint(
                batch_id=f"daily_{date}",
                timestamp=datetime.combine(date, datetime.min.time(), tzinfo=timezone.utc),
                total_records=total_quarantined,  # approximate
                quarantined_count=total_quarantined,
                quarantine_rate_pct=0.0,  # would need total records
                top_violations=violation_counts,
            ))
        
        return sorted(daily_stats, key=lambda x: x.timestamp)
    
    def compute_trend_summary(self, days: int = 30) -> QuarantineTrendSummary:
        """Compute overall trend summary."""
        trends = self.compute_daily_trends(days)
        
        if not trends:
            return QuarantineTrendSummary(
                total_batches=0,
                total_records=0,
                total_quarantined=0,
                avg_quarantine_rate=0.0,
                trend_direction="stable",
                top_violations_overall={},
                recent_trend=[],
            )
        
        total_quarantined = sum(t.quarantined_count for t in trends)
        total_batches = len(trends)
        
        # Aggregate violations
        all_violations: Dict[str, int] = {}
        for t in trends:
            for rule, count in t.top_violations.items():
                all_violations[rule] = all_violations.get(rule, 0) + count
        
        # Determine trend direction
        if len(trends) >= 2:
            recent_rates = [t.quarantine_rate_pct for t in trends[-7:]]
            older_rates = [t.quarantine_rate_pct for t in trends[-14:-7]]
            if recent_rates and older_rates:
                recent_avg = np.mean(recent_rates)
                older_avg = np.mean(older_rates)
                if recent_avg < older_avg * 0.9:
                    trend_direction = "improving"
                elif recent_avg > older_avg * 1.1:
                    trend_direction = "degrading"
                else:
                    trend_direction = "stable"
            else:
                trend_direction = "stable"
        else:
            trend_direction = "stable"
        
        # Recent trend for chart
        recent_trend = [
            {
                "date": t.timestamp.isoformat(),
                "quarantined": t.quarantined_count,
                "rate_pct": t.quarantine_rate_pct,
            }
            for t in trends[-14:]
        ]
        
        return QuarantineTrendSummary(
            total_batches=total_batches,
            total_records=sum(t.total_records for t in trends),
            total_quarantined=total_quarantined,
            avg_quarantine_rate=0.0,
            trend_direction=trend_direction,
            top_violations_overall=dict(sorted(all_violations.items(), key=lambda x: x[1], reverse=True)[:10]),
            recent_trend=recent_trend,
        )


def compute_quarantine_trends(cfg: Optional[PipelineConfig] = None, days: int = 30) -> QuarantineTrendSummary:
    """Convenience function to compute quarantine trends."""
    analyzer = QuarantineTrendAnalyzer(cfg)
    return analyzer.compute_trend_summary(days)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    
    summary = compute_quarantine_trends(days=args.days)
    
    if args.json:
        print(json.dumps(summary, default=str))
    else:
        print(f"Quarantine Trend Summary (last {args.days} days)")
        print(f"  Total Batches: {summary.total_batches}")
        print(f"  Total Quarantined: {summary.total_quarantined}")
        print(f"  Trend: {summary.trend_direction}")
        print(f"  Top Violations: {summary.top_violations_overall}")