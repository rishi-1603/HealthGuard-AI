#!/usr/bin/env python3
"""
HealthGuard 360 - Load Benchmark Suite (DE-015)

Executes synthetic load benchmarks at 10k, 50k, 100k records
with latency and throughput metrics collection.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import random
import statistics
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

# Add project root to path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.config import PipelineConfig
from pipeline.bronze.ingestor import load_bronze
from pipeline.silver.transformer import transform_to_silver
from pipeline.gold.aggregator import build_gold_marts
from pipeline.dbt.runner import DbtRunner

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BenchmarkResult:
    """Immutable benchmark result."""
    benchmark_id: str
    load_size: int
    started_at: str
    completed_at: str
    duration_seconds: float
    records_per_second: float
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    errors: int
    stages: Dict[str, Dict[str, float]]
    metadata: Dict[str, Any]


@dataclass
class StageMetrics:
    """Metrics for a single pipeline stage."""
    stage_name: str
    durations: List[float] = field(default_factory=list)
    errors: int = 0

    def add(self, duration: float):
        self.durations.append(duration)

    def to_dict(self) -> Dict[str, float]:
        if not self.durations:
            return {
                "count": 0,
                "avg_ms": 0.0,
                "p50_ms": 0.0,
                "p95_ms": 0.0,
                "p99_ms": 0.0,
                "min_ms": 0.0,
                "max_ms": 0.0,
                "errors": self.errors,
            }
        durations = sorted(self.durations)
        return {
            "count": len(durations),
            "avg_ms": statistics.mean(durations) * 1000,
            "p50_ms": durations[len(durations) // 2] * 1000,
            "p95_ms": durations[int(len(durations) * 0.95)] * 1000,
            "p99_ms": durations[int(len(durations) * 0.99)] * 1000,
            "min_ms": min(durations) * 1000,
            "max_ms": max(durations) * 1000,
            "errors": self.errors,
        }


class LoadBenchmark:
    """
    Load benchmark runner for HealthGuard 360 pipeline.
    Executes end-to-end pipeline at specified load sizes.
    """

    def __init__(self, config: Optional[PipelineConfig] = None):
        self.cfg = config or PipelineConfig()
        self.repo_root = ROOT
        self.results_dir = self.repo_root / "benchmarks" / "results"
        self.results_dir.mkdir(parents=True, exist_ok=True)

    def _generate_synthetic_data(self, num_records: int) -> pd.DataFrame:
        """Generate synthetic clinical data for benchmarking."""
        import numpy as np

        np.random.seed(42)
        conditions = ["Heart Attack", "Heart Disease", "Diabetes", "Hypertension", 
                     "Asthma", "Stroke", "Cancer", "CKD", "COPD"]
        genders = ["Male", "Female", "Other"]
        outcomes = ["Recovered", "Stable", "Critical"]
        readmissions = ["Yes", "No"]

        records = []
        for i in range(num_records):
            condition = random.choice(conditions)
            records.append({
                "Patient_ID": f"BENCH-{i:06d}",
                "Age": random.randint(18, 90),
                "Gender": random.choice(genders),
                "Condition": condition,
                "Procedure": f"Procedure_{random.randint(1, 50)}",
                "Cost": round(random.uniform(1000, 50000), 2),
                "Length_of_Stay": random.randint(1, 30),
                "Readmission": random.choice(readmissions),
                "Outcome": random.choice(outcomes),
                "Satisfaction": random.randint(1, 5),
            })

        return pd.DataFrame(records)

    async def run_benchmark(self, load_size: int) -> BenchmarkResult:
        """Execute full pipeline benchmark for given load size."""
        benchmark_id = f"bench_{load_size}_{int(time.time())}"
        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc).isoformat()

        logger.info(f"Starting benchmark {benchmark_id} with {load_size:,} records")

        # Stage metrics
        stages: Dict[str, StageMetrics] = {
            "bronze_ingest": StageMetrics("bronze_ingest"),
            "silver_transform": StageMetrics("silver_transform"),
            "gold_aggregate": StageMetrics("gold_aggregate"),
            "dbt_build": StageMetrics("dbt_build"),
        }
        total_errors = 0

        # Generate synthetic data
        synthetic_df = self._generate_synthetic_data(load_size)

        # Save to temp CSV for bronze ingestion
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, prefix=f'bench_{load_size}_') as f:
            temp_csv = f.name
            synthetic_df.to_csv(f, index=False)

        try:
            # Override source CSV for benchmark
            original_source = self.cfg.source_csv
            self.cfg.source_csv = temp_csv

            try:
                # Stage 1: Bronze Ingestion
                stage_start = time.perf_counter()
                bronze_res = load_bronze(self.cfg)
                stages["bronze_ingest"].add(time.perf_counter() - stage_start)

                # Stage 2: Silver Transform
                stage_start = time.perf_counter()
                silver_res = transform_to_silver(self.cfg)
                stages["silver_transform"].add(time.perf_counter() - stage_start)

                # Stage 3: Gold Aggregation
                stage_start = time.perf_counter()
                gold_res = build_gold_marts(self.cfg)
                stages["gold_aggregate"].add(time.perf_counter() - stage_start)

                # Stage 4: DBT Build
                stage_start = time.perf_counter()
                project_dir = REPO_ROOT / "warehouse" / "dbt_healthguard"
                if project_dir.exists():
                    runner = DbtRunner(project_dir=project_dir)
                    dbt_res = runner.run()
                    stages["dbt_build"].add(time.perf_counter() - stage_start)

            finally:
                # Restore original source
                self.cfg.source_csv = original_source
                if os.path.exists(temp_csv):
                    os.unlink(temp_csv)

        except Exception as e:
            logger.error(f"Benchmark failed: {e}")
            total_errors += 1
            # Still record partial results

        end_time = time.perf_counter()
        completed_at = datetime.now(timezone.utc).isoformat()
        duration = end_time - start_time

        # Calculate overall metrics
        all_durations = []
        for sm in stages.values():
            all_durations.extend(sm.durations)

        if all_durations:
            all_latencies_ms = [d * 1000 for d in all_durations]
            avg_latency = statistics.mean(all_latencies_ms)
            p50 = sorted(all_latencies_ms)[len(all_latencies_ms) // 2]
            p95 = sorted(all_latencies_ms)[int(len(all_latencies_ms) * 0.95)]
            p99 = sorted(all_latencies_ms)[int(len(all_latencies_ms) * 0.99)]
        else:
            avg_latency = p50 = p95 = p99 = 0.0

        records_per_second = load_size / duration if duration > 0 else 0

        # Stage breakdown
        stage_dict = {}
        for name, sm in stages.items():
            stage_dict[name] = sm.to_dict()

        result = BenchmarkResult(
            benchmark_id=benchmark_id,
            load_size=load_size,
            started_at=started_at,
            completed_at=completed_at,
            duration_seconds=round(duration, 3),
            records_per_second=round(records_per_second, 2),
            avg_latency_ms=round(avg_latency, 2),
            p50_latency_ms=round(p50, 2),
            p95_latency_ms=round(p95, 2),
            p99_latency_ms=round(p99, 2),
            errors=total_errors,
            stages=stage_dict,
            metadata={
                "python_version": sys.version.split()[0],
                "load_size": load_size,
            },
        )

        return result

    def run_all_sizes(self, sizes: List[int] = None) -> List[BenchmarkResult]:
        """Run benchmarks for all specified load sizes."""
        sizes = sizes or [10000, 50000, 100000]
        results = []

        for size in sizes:
            logger.info(f"\n{'='*60}")
            logger.info(f"Running benchmark for {size:,} records")
            logger.info(f"{'='*60}")

            result = asyncio.run(self.run_benchmark(size))
            results.append(result)

            # Save individual result
            self._save_result(result)

            logger.info(f"Completed {size:,} records: {result.records_per_second:,.0f} rec/s, "
                       f"p95 latency: {result.p95_latency_ms:.1f}ms")

            # Brief pause between runs
            await asyncio.sleep(2)

        # Save combined results
        self._save_combined_results(results)

        return results

    def _save_result(self, result: BenchmarkResult):
        """Save individual benchmark result."""
        result_file = self.results_dir / f"{result.benchmark_id}.json"
        with open(result_file, 'w') as f:
            json.dump(asdict(result), f, indent=2, default=str)

    def _save_combined_results(self, results: List[BenchmarkResult]):
        """Save combined benchmark report."""
        report = {
            "benchmark_suite": "HealthGuard 360 Load Benchmark",
            "executed_at": datetime.now(timezone.utc).isoformat(),
            "environment": {
                "python_version": sys.version.split()[0],
                "total_runs": len(results),
            },
            "results": [asdict(r) for r in results],
            "summary": {
                "total_records_processed": sum(r.load_size for r in results),
                "total_duration_seconds": sum(r.duration_seconds for r in results),
                "avg_records_per_second": statistics.mean([r.records_per_second for r in results]),
                "avg_p95_latency_ms": statistics.mean([r.p95_latency_ms for r in results]),
            },
        }

        report_file = self.results_dir / f"benchmark_report_{int(time.time())}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2, default=str)

        # Also generate markdown report
        md_file = self.results_dir / f"benchmark_report_{int(time.time())}.md"
        with open(md_file, 'w') as f:
            f.write(self._generate_markdown_report(results))

    def _generate_markdown_report(self, results: List[BenchmarkResult]) -> str:
        """Generate markdown benchmark report."""
        lines = [
            "# HealthGuard 360 - Load Benchmark Report",
            f"\n**Executed**: {datetime.now(timezone.utc).isoformat()}",
            f"**Environment**: Python {sys.version.split()[0]}",
            f"**Total Runs**: {len(results)}",
            "",
            "## Summary",
            "",
            "| Metric | Value |",
            "|--------|-------|",
            f"| Total Records Processed | {sum(r.load_size for r in results):,} |",
            f"| Total Duration | {sum(r.duration_seconds for r in results):.1f}s |",
            f"| Avg Throughput | {statistics.mean([r.records_per_second for r in results]):,.0f} rec/s |",
            f"| Avg p95 Latency | {statistics.mean([r.p95_latency_ms for r in results]):.1f}ms |",
            "",
            "## Detailed Results",
            "",
            "| Load Size | Duration (s) | Throughput (rec/s) | p50 Latency (ms) | p95 Latency (ms) | p99 Latency (ms) | Errors |",
            "|-----------|-------------|-------------------|------------------|------------------|------------------|--------|",
        ]

        for r in results:
            lines.append(
                f"| {r.load_size:,} | {r.duration_seconds:.1f} | "
                f"{r.records_per_second:,.0f} | {r.p50_latency_ms:.1f} | "
                f"{r.p95_latency_ms:.1f} | {r.p99_latency_ms:.1f} | {r.errors} |"
            )

        lines.extend([
            "",
            "## Stage Breakdown",
            "",
            "| Stage | Count | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) | Errors |",
            "|-------|-------|----------|----------|----------|----------|--------|",
        ])

        for r in results:
            for stage_name, metrics in r.stages.items():
                if metrics.get("count", 0) > 0:
                    lines.append(
                        f"| {stage_name} | {metrics['count']} | "
                        f"{metrics['avg_ms']:.1f} | {metrics['p50_ms']:.1f} | "
                        f"{metrics['p95_ms']:.1f} | {metrics['p99_ms']:.1f} | {metrics['errors']} |"
                    )

        return "\n".join(lines)


# Missing imports
from dataclasses import field
import tempfile


def main():
    parser = argparse.ArgumentParser(description="HealthGuard 360 Load Benchmark")
    parser.add_argument("--sizes", nargs="+", type=int, default=[10000, 50000, 100000],
                        help="Load sizes to benchmark")
    parser.add_argument("--output", type=str, default="benchmarks/results",
                        help="Output directory for results")
    parser.add_argument("--async", action="store_true", help="Run async benchmarks")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    benchmark = LoadBenchmark()
    benchmark.results_dir = Path(args.output)
    benchmark.results_dir.mkdir(parents=True, exist_ok=True)

    if args.async:
        results = asyncio.run(benchmark.run_all_sizes(args.sizes))
    else:
        # Run synchronously
        results = []
        for size in args.sizes:
            result = asyncio.run(benchmark.run_benchmark(size))
            results.append(result)
            benchmark._save_result(result)

        benchmark._save_combined_results(results)

    # Print summary
    print("\n" + "="*60)
    print("BENCHMARK COMPLETE")
    print("="*60)
    for r in results:
        print(f"{r.load_size:>8,} records: {r.records_per_second:>10,.0f} rec/s | "
              f"p50: {r.p50_latency_ms:>6.1f}ms | p95: {r.p95_latency_ms:>6.1f}ms | "
              f"p99: {r.p99_latency_ms:>6.1f}ms | Errors: {r.errors}")


if __name__ == "__main__":
    main()