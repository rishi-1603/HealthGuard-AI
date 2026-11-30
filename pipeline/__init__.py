"""HealthGuard AI — Data Engineering Pipeline (Medallion Architecture).

Layers:
  Bronze  — raw ingestion: CSV → warehouse, schema-validated, immutable.
  Silver  — cleaned, normalised, derived columns, quality-gate enforced.
  Gold    — aggregated analytics mart tables ready for BI consumption.
"""

__version__ = "1.0.0"

# Expose submodules for easy importing
import pipeline.bronze
import pipeline.silver
import pipeline.gold
import pipeline.bronze.ingestor
import pipeline.silver.transformer
import pipeline.silver.quality
import pipeline.audit.lineage
import pipeline.dbt.runner
import pipeline.gold.aggregator
import pipeline.config
import pipeline.audit.lineage
import pipeline.dbt.runner
import pipeline.gold.aggregator
import pipeline.ingestion
import pipeline.engine
