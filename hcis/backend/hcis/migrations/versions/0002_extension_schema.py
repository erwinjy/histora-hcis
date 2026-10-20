"""Additive v1.7 architecture-freeze schema.

Creates only tables that do not exist yet, importing the additive models against
the locked ``Base``. No locked table is altered, renamed or re-pointed: this
migration is purely additive, which is what the Code Lock policy allows
(Level-B controlled extension).
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from hcis.domain.models import Base
from hcis.domain import models_ext  # noqa: F401  registers additive tables on Base

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

ADDITIVE_TABLES = [
    "hcis_meta", "workspace_components", "vault_fixity_checks", "adjudications",
    "missingness_states", "variant_groups", "independence_clusters", "genealogy_analyses",
    "proxy_interpretations", "derived_states", "parsed_artifacts", "extraction_runs",
    "rule_versions", "reign_eras", "calendar_conversion_rules", "lunar_month_rows",
    "historical_units", "conversion_rules", "currency_exchange_rates",
    "text_normalization_candidates", "external_candidates", "source_snapshots",
    "research_run_manifests", "regression_runs", "golden_case_results", "source_gaps",
    "coverage_calculations", "dataset_ingest_reports", "model_budget_policies",
    "model_benchmark_runs", "prompt_templates", "acquisition_queries", "acquisition_jobs",
    "dedup_decisions", "source_watches", "acquisition_events", "job_events",
    "graph_projection_snapshots",
    "world_states", "information_sets", "beliefs", "decisions", "causal_relations",
    "feedback_loops", "shocks", "scenarios", "historical_memories", "alternative_explanations",
]


def upgrade() -> None:
    bind = op.get_bind()
    existing = {r[0] for r in bind.execute(sa.text("SELECT name FROM sqlite_master WHERE type='table'")).all()}
    to_create = [t for t in ADDITIVE_TABLES if t not in existing]
    if not to_create:
        return
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[t] for t in to_create])


def downgrade() -> None:
    bind = op.get_bind()
    existing = {r[0] for r in bind.execute(sa.text("SELECT name FROM sqlite_master WHERE type='table'")).all()}
    for table in reversed(ADDITIVE_TABLES):
        if table in existing:
            Base.metadata.tables[table].drop(bind=bind, checkfirst=True)
