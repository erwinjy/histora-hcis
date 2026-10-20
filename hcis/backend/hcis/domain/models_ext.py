"""Additive domain tables for the v1.7 architecture freeze.

``hcis.domain.models`` is a Level-A locked contract and is byte-frozen, so the
objects v1.7 still requires are declared here against the *same* ``Base``
metadata. Nothing in this module renames, re-points or reinterprets a locked
table: locked semantics stay authoritative and these tables only add what the
freeze demanded (missingness, independence clustering, proxy interpretation,
calendar/metrology rule stores, philology candidates, acquisition bookkeeping,
reproducibility manifests, regression results, coverage gaps and the reserved
world-model / long-horizon-memory hooks).

Reserved future-hook tables are intentionally empty at RC0 but are reachable by
stable ID from RC0 objects, so adding them later is not a breaking migration.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from hcis.core.enums import JobStatus  # locked enum, reused not redefined
from hcis.domain.models import Base, TimestampMixin


# --------------------------------------------------------------------------- #
# workspace / storage bookkeeping
# --------------------------------------------------------------------------- #
class HcisMeta(Base):
    """Key/value store living *inside* the database so workspace identity
    survives a drive-letter change and cannot be faked by editing config."""
    __tablename__ = "hcis_meta"
    key: Mapped[str] = mapped_column(String, primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class WorkspaceComponent(Base, TimestampMixin):
    """Per-component storage roots, allowing DB / vault / derived / cache /
    logs / backups to live on different volumes as the spec requires."""
    __tablename__ = "workspace_components"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    component: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)
    volume_label: Mapped[Optional[str]] = mapped_column(String)
    state: Mapped[str] = mapped_column(String, default="READY")
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class VaultFixityCheck(Base, TimestampMixin):
    __tablename__ = "vault_fixity_checks"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_version_id: Mapped[str] = mapped_column(ForeignKey("source_versions.id"), index=True)
    expected_sha256: Mapped[str] = mapped_column(String(64))
    actual_sha256: Mapped[Optional[str]] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String, default="UNKNOWN")
    checked_by: Mapped[str] = mapped_column(String, default="FIXITY_SWEEP")


class Adjudication(Base, TimestampMixin):
    """Explicit human correction / adjudication. Human input is an *override
    record*, never an in-place edit of a source or of derived truth."""
    __tablename__ = "adjudications"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    object_type: Mapped[str] = mapped_column(String, nullable=False)
    object_ref: Mapped[str] = mapped_column(String, nullable=False, index=True)
    action: Mapped[str] = mapped_column(String, nullable=False)
    before_json: Mapped[dict] = mapped_column(JSON, default=dict)
    after_json: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[str] = mapped_column(Text)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    actor: Mapped[str] = mapped_column(String, default="USER")
    lock_level: Mapped[str] = mapped_column(String, default="SOFT")
    supersedes_adjudication_id: Mapped[Optional[str]] = mapped_column(ForeignKey("adjudications.id"))


# --------------------------------------------------------------------------- #
# epistemic completeness
# --------------------------------------------------------------------------- #
class MissingnessState(Base, TimestampMixin):
    __tablename__ = "missingness_states"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    subject_ref: Mapped[str] = mapped_column(String, nullable=False, index=True)
    dimension: Mapped[Optional[str]] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, nullable=False, default="UNKNOWN")
    reason: Mapped[Optional[str]] = mapped_column(Text)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    last_evaluated: Mapped[Optional[datetime]] = mapped_column(DateTime)


class VariantGroup(Base, TimestampMixin):
    """Locus-level grouping for TextualVariant rows (locked table holds the
    individual readings); keeps the two-sided display possible."""
    __tablename__ = "variant_groups"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    normalized_locus: Mapped[str] = mapped_column(String, nullable=False, index=True)
    anchor_source_version_id: Mapped[Optional[str]] = mapped_column(ForeignKey("source_versions.id"))
    anchor_text: Mapped[Optional[str]] = mapped_column(Text)
    member_location_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="UNKNOWN")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    detection_method: Mapped[Optional[str]] = mapped_column(String)


class IndependenceCluster(Base, TimestampMixin):
    """One cluster of SourceVersions that ultimately depend on a single
    upstream witness. Raw count vs cluster count is the whole point."""
    __tablename__ = "independence_clusters"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope_key: Mapped[str] = mapped_column(String, nullable=False, index=True)
    representative_version_id: Mapped[str] = mapped_column(ForeignKey("source_versions.id"), index=True)
    member_version_ids: Mapped[list] = mapped_column(JSON, default=list)
    method: Mapped[str] = mapped_column(String, default="GENEALOGY_ANALYSIS")
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    computed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class GenealogyAnalysis(Base, TimestampMixin):
    __tablename__ = "genealogy_analyses"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope_key: Mapped[str] = mapped_column(String, nullable=False, index=True)
    raw_source_count: Mapped[int] = mapped_column(Integer, default=0)
    independent_cluster_count: Mapped[int] = mapped_column(Integer, default=0)
    relation_ids: Mapped[list] = mapped_column(JSON, default=list)
    method: Mapped[str] = mapped_column(String, default="TRANSMISSION_GRAPH")
    notes_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ProxyInterpretation(Base, TimestampMixin):
    """Turning a proxy into a candidate historical variable. The proxy
    Observation itself is never rewritten."""
    __tablename__ = "proxy_interpretations"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    proxy_observation_id: Mapped[str] = mapped_column(ForeignKey("observations.id"), index=True)
    target_variable: Mapped[str] = mapped_column(String, nullable=False)
    interpretation_method: Mapped[str] = mapped_column(String, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    uncertainty_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String, default="CANDIDATE")
    model_version: Mapped[Optional[str]] = mapped_column(String)
    prompt_version: Mapped[Optional[str]] = mapped_column(String)
    extraction_run_id: Mapped[Optional[str]] = mapped_column(String)


class DerivedState(Base, TimestampMixin):
    """Freshness/staleness of derived objects. Locked tables have no ``stale``
    column, so staleness is carried out-of-band rather than by editing them."""
    __tablename__ = "derived_states"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    derived_ref: Mapped[str] = mapped_column(String, nullable=False, unique=True, index=True)
    derived_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False)
    stale_reason: Mapped[Optional[str]] = mapped_column(Text)
    generation: Mapped[int] = mapped_column(Integer, default=1)
    extraction_run_id: Mapped[Optional[str]] = mapped_column(String)
    current_ref: Mapped[Optional[str]] = mapped_column(String)
    upstream_versions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    last_recomputed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class ParsedArtifact(Base, TimestampMixin):
    """Raw parser / OCR / model output kept *outside* the truth tables."""
    __tablename__ = "parsed_artifacts"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_version_id: Mapped[Optional[str]] = mapped_column(ForeignKey("source_versions.id"), index=True)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    storage_path: Mapped[Optional[str]] = mapped_column(Text)
    sha256: Mapped[Optional[str]] = mapped_column(String(64))
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    diagnostics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    component: Mapped[Optional[str]] = mapped_column(String)
    component_version: Mapped[Optional[str]] = mapped_column(String)
    model_version: Mapped[Optional[str]] = mapped_column(String)
    prompt_version: Mapped[Optional[str]] = mapped_column(String)
    schema_valid: Mapped[Optional[bool]] = mapped_column(Boolean)


class ExtractionRun(Base, TimestampMixin):
    __tablename__ = "extraction_runs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    task_class: Mapped[str] = mapped_column(String, nullable=False, index=True)
    source_version_id: Mapped[Optional[str]] = mapped_column(ForeignKey("source_versions.id"), index=True)
    job_id: Mapped[Optional[str]] = mapped_column(String)
    provider_id: Mapped[Optional[str]] = mapped_column(String)
    model_profile_id: Mapped[Optional[str]] = mapped_column(String)
    model_id: Mapped[Optional[str]] = mapped_column(String)
    prompt_version: Mapped[Optional[str]] = mapped_column(String)
    rule_version: Mapped[Optional[str]] = mapped_column(String)
    parser_version: Mapped[Optional[str]] = mapped_column(String)
    extraction_schema_version: Mapped[Optional[str]] = mapped_column(String)
    application_version: Mapped[Optional[str]] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default=JobStatus.QUEUED.value)
    counts_json: Mapped[dict] = mapped_column(JSON, default=dict)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class RuleVersion(Base, TimestampMixin):
    __tablename__ = "rule_versions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    kind: Mapped[str] = mapped_column(String, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    content_sha256: Mapped[Optional[str]] = mapped_column(String(64))
    notes: Mapped[Optional[str]] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("kind", "name", "version", name="uq_rule_version"),)


# --------------------------------------------------------------------------- #
# calendar / metrology rule stores
# --------------------------------------------------------------------------- #
class ReignEra(Base, TimestampMixin):
    __tablename__ = "reign_eras"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    reign_title: Mapped[str] = mapped_column(String, nullable=False, index=True)
    dynastic_name: Mapped[Optional[str]] = mapped_column(String)
    sovereign: Mapped[Optional[str]] = mapped_column(String)
    start_ce: Mapped[int] = mapped_column(Integer)
    end_ce: Mapped[int] = mapped_column(Integer)
    year_one_start: Mapped[Optional[str]] = mapped_column(String)
    variant_names_json: Mapped[list] = mapped_column(JSON, default=list)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    rule_version: Mapped[Optional[str]] = mapped_column(String)
    __table_args__ = (UniqueConstraint("reign_title", "start_ce", name="uq_reign_era"),)


class CalendarConversionRule(Base, TimestampMixin):
    __tablename__ = "calendar_conversion_rules"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    system: Mapped[str] = mapped_column(String, nullable=False)
    scope_json: Mapped[dict] = mapped_column(JSON, default=dict)
    algorithm: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list)
    uncertainty_json: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String, default="CANDIDATE")


class LunarMonthTable(Base, TimestampMixin):
    """Empirically sourced leap-month data per year; RC0 ships what it can and
    marks the rest UNKNOWN rather than guessing."""
    __tablename__ = "lunar_month_rows"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    ce_year: Mapped[int] = mapped_column(Integer, index=True)
    leap_month: Mapped[Optional[int]] = mapped_column(Integer)
    month_lengths_json: Mapped[dict] = mapped_column(JSON, default=dict)
    new_year_gregorian: Mapped[Optional[str]] = mapped_column(String)
    source: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    rule_version: Mapped[Optional[str]] = mapped_column(String)


class HistoricalUnit(Base, TimestampMixin):
    __tablename__ = "historical_units"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    unit_name: Mapped[str] = mapped_column(String, nullable=False, index=True)
    quantity_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    valid_time_start: Mapped[Optional[str]] = mapped_column(String)
    valid_time_end: Mapped[Optional[str]] = mapped_column(String)
    valid_place: Mapped[Optional[str]] = mapped_column(String)
    institutional_context: Mapped[Optional[str]] = mapped_column(String)
    official_or_practical: Mapped[str] = mapped_column(String, default="UNKNOWN")
    definition: Mapped[Optional[str]] = mapped_column(Text)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)


class ConversionRule(Base, TimestampMixin):
    __tablename__ = "conversion_rules"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    from_unit: Mapped[str] = mapped_column(String, nullable=False, index=True)
    to_unit: Mapped[str] = mapped_column(String, nullable=False)
    valid_time_start: Mapped[Optional[str]] = mapped_column(String)
    valid_time_end: Mapped[Optional[str]] = mapped_column(String)
    valid_place: Mapped[Optional[str]] = mapped_column(String)
    institutional_context: Mapped[Optional[str]] = mapped_column(String)
    formula: Mapped[Optional[str]] = mapped_column(Text)
    factor_min: Mapped[Optional[float]] = mapped_column(Float)
    factor_expected: Mapped[Optional[float]] = mapped_column(Float)
    factor_max: Mapped[Optional[float]] = mapped_column(Float)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    uncertainty_json: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[str] = mapped_column(String, default="1")
    status: Mapped[str] = mapped_column(String, default="CANDIDATE")


class CurrencyExchangeRate(Base, TimestampMixin):
    """Exchange ratios are historical data, so they are time/place-scoped
    observations rather than a global constant."""
    __tablename__ = "currency_exchange_rates"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    from_currency: Mapped[str] = mapped_column(String, nullable=False, index=True)
    to_currency: Mapped[str] = mapped_column(String, nullable=False)
    time_start: Mapped[Optional[str]] = mapped_column(String)
    time_end: Mapped[Optional[str]] = mapped_column(String)
    place: Mapped[Optional[str]] = mapped_column(String)
    ratio_min: Mapped[Optional[float]] = mapped_column(Float)
    ratio_expected: Mapped[Optional[float]] = mapped_column(Float)
    ratio_max: Mapped[Optional[float]] = mapped_column(Float)
    basis: Mapped[Optional[str]] = mapped_column(Text)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    uncertainty_json: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[str] = mapped_column(String, default="1")


class TextNormalizationCandidate(Base, TimestampMixin):
    __tablename__ = "text_normalization_candidates"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_layer_id: Mapped[Optional[str]] = mapped_column(ForeignKey("text_layers.id"), index=True)
    source_location_id: Mapped[Optional[str]] = mapped_column(ForeignKey("source_locations.id"), index=True)
    original_text: Mapped[str] = mapped_column(Text)
    normalized_text: Mapped[str] = mapped_column(Text)
    change_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    rule_id: Mapped[Optional[str]] = mapped_column(String)
    rule_version: Mapped[Optional[str]] = mapped_column(String)
    model_profile_id: Mapped[Optional[str]] = mapped_column(String)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String, default="CANDIDATE")
    extraction_run_id: Mapped[Optional[str]] = mapped_column(String)


# --------------------------------------------------------------------------- #
# external benchmarks (read-only candidates, never truth)
# --------------------------------------------------------------------------- #
class ExternalCandidate(Base, TimestampMixin):
    __tablename__ = "external_candidates"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    provider_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    provider_kind: Mapped[str] = mapped_column(String, nullable=False)
    external_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    label: Mapped[Optional[str]] = mapped_column(Text)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    license: Mapped[Optional[str]] = mapped_column(Text)
    provenance_json: Mapped[dict] = mapped_column(JSON, default=dict)
    retrieved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    hcis_ref: Mapped[Optional[str]] = mapped_column(String, index=True)
    match_confidence: Mapped[float] = mapped_column(Float, default=0.0)


# --------------------------------------------------------------------------- #
# reproducibility / research
# --------------------------------------------------------------------------- #
class SourceSnapshot(Base, TimestampMixin):
    __tablename__ = "source_snapshots"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    workspace_id: Mapped[Optional[str]] = mapped_column(String)
    manifest_json: Mapped[dict] = mapped_column(JSON, default=dict)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_version_ids: Mapped[list] = mapped_column(JSON, default=list)
    counts_json: Mapped[dict] = mapped_column(JSON, default=dict)


class ResearchRunManifest(Base, TimestampMixin):
    """Complements the locked research_runs row with the full reproducibility
    record v1.7 demands (claim/observation hashes, exact calls, versions)."""
    __tablename__ = "research_run_manifests"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    research_run_id: Mapped[str] = mapped_column(ForeignKey("research_runs.id"), unique=True, index=True)
    claim_set_hash: Mapped[Optional[str]] = mapped_column(String(64))
    observation_set_hash: Mapped[Optional[str]] = mapped_column(String(64))
    entity_resolution_hash: Mapped[Optional[str]] = mapped_column(String(64))
    genealogy_hash: Mapped[Optional[str]] = mapped_column(String(64))
    model_calls_json: Mapped[list] = mapped_column(JSON, default=list)
    prompt_versions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    rule_versions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    parser_versions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    schema_versions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    application_version: Mapped[Optional[str]] = mapped_column(String)
    third_party_lock_version: Mapped[Optional[str]] = mapped_column(String)
    routing_policy_version: Mapped[Optional[str]] = mapped_column(String)
    uncertainty_summary_json: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class RegressionRun(Base, TimestampMixin):
    __tablename__ = "regression_runs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    component: Mapped[str] = mapped_column(String, nullable=False, index=True)
    from_version: Mapped[Optional[str]] = mapped_column(String)
    to_version: Mapped[str] = mapped_column(String, nullable=False)
    golden_corpus_version: Mapped[str] = mapped_column(String, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    per_task_json: Mapped[dict] = mapped_column(JSON, default=dict)
    pass_count: Mapped[int] = mapped_column(Integer, default=0)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    hallucinated_locator_count: Mapped[int] = mapped_column(Integer, default=0)
    promotion_decision: Mapped[str] = mapped_column(String, default="BLOCKED_PENDING_REVIEW")
    threshold_json: Mapped[dict] = mapped_column(JSON, default=dict)
    notes_json: Mapped[dict] = mapped_column(JSON, default=dict)
    run_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class GoldenCaseResult(Base, TimestampMixin):
    __tablename__ = "golden_case_results"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    regression_run_id: Mapped[str] = mapped_column(ForeignKey("regression_runs.id"), index=True)
    golden_case_id: Mapped[str] = mapped_column(ForeignKey("golden_cases.id"), index=True)
    task_class: Mapped[str] = mapped_column(String, nullable=False, index=True)
    actual_json: Mapped[dict] = mapped_column(JSON, default=dict)
    outcome: Mapped[str] = mapped_column(String, default="UNKNOWN")
    diff_json: Mapped[dict] = mapped_column(JSON, default=dict)
    json_valid: Mapped[Optional[bool]] = mapped_column(Boolean)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)
    estimated_cost: Mapped[Optional[float]] = mapped_column(Float)
    error: Mapped[Optional[str]] = mapped_column(Text)


class SourceGap(Base, TimestampMixin):
    __tablename__ = "source_gaps"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    gap_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text)
    dimension_json: Mapped[dict] = mapped_column(JSON, default=dict)
    related_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    severity: Mapped[str] = mapped_column(String, default="MEDIUM")
    status: Mapped[str] = mapped_column(String, default="OPEN")
    created_by: Mapped[str] = mapped_column(String, default="COVERAGE_ENGINE")
    acquisition_query_id: Mapped[Optional[str]] = mapped_column(ForeignKey("acquisition_queries.id"))
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class CoverageCalculation(Base, TimestampMixin):
    __tablename__ = "coverage_calculations"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope_key: Mapped[str] = mapped_column(String, nullable=False, index=True)
    cell_ids: Mapped[list] = mapped_column(JSON, default=list)
    dimensions_json: Mapped[dict] = mapped_column(JSON, default=dict)
    bias_profile_json: Mapped[dict] = mapped_column(JSON, default=dict)
    certainty_modifier: Mapped[Optional[float]] = mapped_column(Float)
    last_calculated: Mapped[Optional[datetime]] = mapped_column(DateTime)


class DatasetIngestReport(Base, TimestampMixin):
    __tablename__ = "dataset_ingest_reports"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    source_version_id: Mapped[str] = mapped_column(ForeignKey("source_versions.id"), index=True)
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    observation_count: Mapped[int] = mapped_column(Integer, default=0)
    parse_error_count: Mapped[int] = mapped_column(Integer, default=0)
    missingness_json: Mapped[dict] = mapped_column(JSON, default=dict)
    duplicate_candidates_json: Mapped[list] = mapped_column(JSON, default=list)
    unit_conflicts_json: Mapped[list] = mapped_column(JSON, default=list)
    unresolved_time_count: Mapped[int] = mapped_column(Integer, default=0)
    unresolved_place_count: Mapped[int] = mapped_column(Integer, default=0)
    unresolved_unit_count: Mapped[int] = mapped_column(Integer, default=0)
    mapping_json: Mapped[dict] = mapped_column(JSON, default=dict)
    quality_json: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- #
# model control additions
# --------------------------------------------------------------------------- #
class ModelBudgetPolicy(Base, TimestampMixin):
    __tablename__ = "model_budget_policies"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope: Mapped[str] = mapped_column(String, default="GLOBAL")
    task_class: Mapped[Optional[str]] = mapped_column(String, index=True)
    daily_usd_limit: Mapped[Optional[float]] = mapped_column(Float)
    monthly_usd_limit: Mapped[Optional[float]] = mapped_column(Float)
    per_task_max_usd: Mapped[Optional[float]] = mapped_column(Float)
    cloud_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    local_only_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    enforced: Mapped[bool] = mapped_column(Boolean, default=True)


class ModelBenchmarkRun(Base, TimestampMixin):
    __tablename__ = "model_benchmark_runs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    benchmark_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    benchmark_version: Mapped[str] = mapped_column(String, nullable=False)
    model_profile_id: Mapped[str] = mapped_column(ForeignKey("model_profiles.id"), index=True)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict)
    run_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class PromptTemplate(Base, TimestampMixin):
    __tablename__ = "prompt_templates"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    task_class: Mapped[str] = mapped_column(String, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    content: Mapped[str] = mapped_column(Text)
    sha256: Mapped[Optional[str]] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("task_class", "name", "version", name="uq_prompt_version"),)


# --------------------------------------------------------------------------- #
# acquisition additions
# --------------------------------------------------------------------------- #
class AcquisitionQuery(Base, TimestampMixin):
    __tablename__ = "acquisition_queries"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    user_query: Mapped[str] = mapped_column(Text)
    expanded_queries_json: Mapped[list] = mapped_column(JSON, default=list)
    language: Mapped[Optional[str]] = mapped_column(String)
    scope_json: Mapped[dict] = mapped_column(JSON, default=dict)
    source_gap_ref: Mapped[Optional[str]] = mapped_column(String, index=True)
    intent: Mapped[str] = mapped_column(String, default="INDEPENDENT")
    privacy_json: Mapped[dict] = mapped_column(JSON, default=dict)
    generated_by: Mapped[Optional[str]] = mapped_column(String)


class AcquisitionJob(Base, TimestampMixin):
    __tablename__ = "acquisition_jobs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    candidate_id: Mapped[str] = mapped_column(ForeignKey("acquisition_candidates.id"), index=True)
    state: Mapped[str] = mapped_column(String, default="DISCOVERING", index=True)
    download_path: Mapped[Optional[str]] = mapped_column(Text)
    bytes_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    expected_size: Mapped[Optional[int]] = mapped_column(Integer)
    checksum: Mapped[Optional[str]] = mapped_column(String(64))
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_json: Mapped[dict] = mapped_column(JSON, default=dict)
    rights_decision_json: Mapped[dict] = mapped_column(JSON, default=dict)
    #: PHASE L3.1: the *logical* destination.  A ``libraries.library_id`` or NULL
    #: ("not selected yet") -- never a root path, because a relocated or
    #: temporarily offline drive must not invalidate the selection (L3.2 owns
    #: execution against a target that is no longer writable).
    target_library_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    imported_source_version_id: Mapped[Optional[str]] = mapped_column(ForeignKey("source_versions.id"))
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class DedupDecision(Base, TimestampMixin):
    __tablename__ = "dedup_decisions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    candidate_id: Mapped[str] = mapped_column(ForeignKey("acquisition_candidates.id"), index=True)
    matched_candidate_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    matched_source_version_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    layer: Mapped[str] = mapped_column(String, nullable=False)
    outcome: Mapped[str] = mapped_column(String, nullable=False)
    fingerprint: Mapped[Optional[str]] = mapped_column(String(64))
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)


class SourceWatch(Base, TimestampMixin):
    """Reserved monitoring hook; RC0 stores the definition but does not run
    background polling."""
    __tablename__ = "source_watches"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    provider_id: Mapped[Optional[str]] = mapped_column(ForeignKey("source_providers.id"), index=True)
    query_json: Mapped[dict] = mapped_column(JSON, default=dict)
    cadence: Mapped[str] = mapped_column(String, default="MANUAL")
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="HOOK_ONLY")


class AcquisitionEvent(Base, TimestampMixin):
    __tablename__ = "acquisition_events"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    event_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    query_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    candidate_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    job_id: Mapped[Optional[str]] = mapped_column(String, index=True)
    detail_json: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- #
# jobs / graph / search (derived)
# --------------------------------------------------------------------------- #
class JobEvent(Base, TimestampMixin):
    __tablename__ = "job_events"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id"), index=True)
    stage: Mapped[str] = mapped_column(String, nullable=False)
    worker_role: Mapped[Optional[str]] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default=JobStatus.QUEUED.value)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    detail_json: Mapped[dict] = mapped_column(JSON, default=dict)


class GraphProjectionSnapshot(Base, TimestampMixin):
    __tablename__ = "graph_projection_snapshots"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scope_key: Mapped[str] = mapped_column(String, nullable=False, index=True)
    node_count: Mapped[int] = mapped_column(Integer, default=0)
    edge_count: Mapped[int] = mapped_column(Integer, default=0)
    storage_path: Mapped[Optional[str]] = mapped_column(Text)
    content_hash: Mapped[Optional[str]] = mapped_column(String(64))
    edge_evidence_json: Mapped[dict] = mapped_column(JSON, default=dict)
    rebuilt_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


# --------------------------------------------------------------------------- #
# reserved future hooks (empty at RC0, already referenceable)
# --------------------------------------------------------------------------- #
class WorldState(Base, TimestampMixin):
    __tablename__ = "world_states"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    dimension: Mapped[str] = mapped_column(String, nullable=False, index=True)
    variable: Mapped[str] = mapped_column(String, nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict)
    time_start: Mapped[Optional[str]] = mapped_column(String)
    time_end: Mapped[Optional[str]] = mapped_column(String)
    place_ref: Mapped[Optional[str]] = mapped_column(String)
    group_ref: Mapped[Optional[str]] = mapped_column(String)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    uncertainty_json: Mapped[dict] = mapped_column(JSON, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class InformationSet(Base, TimestampMixin):
    __tablename__ = "information_sets"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    actor_ref: Mapped[Optional[str]] = mapped_column(String, index=True)
    at_time: Mapped[Optional[str]] = mapped_column(String)
    known_json: Mapped[list] = mapped_column(JSON, default=list)
    unknown_json: Mapped[list] = mapped_column(JSON, default=list)
    false_or_rumored_json: Mapped[list] = mapped_column(JSON, default=list)
    channel_json: Mapped[dict] = mapped_column(JSON, default=dict)
    delay: Mapped[Optional[str]] = mapped_column(String)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Belief(Base, TimestampMixin):
    __tablename__ = "beliefs"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    actor_ref: Mapped[Optional[str]] = mapped_column(String, index=True)
    proposition: Mapped[str] = mapped_column(Text)
    strength: Mapped[Optional[float]] = mapped_column(Float)
    valid_time_start: Mapped[Optional[str]] = mapped_column(String)
    valid_time_end: Mapped[Optional[str]] = mapped_column(String)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Decision(Base, TimestampMixin):
    __tablename__ = "decisions"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    actor_ref: Mapped[Optional[str]] = mapped_column(String, index=True)
    chosen_action: Mapped[Optional[str]] = mapped_column(Text)
    alternatives_json: Mapped[list] = mapped_column(JSON, default=list)
    constraints_json: Mapped[list] = mapped_column(JSON, default=list)
    incentives_json: Mapped[list] = mapped_column(JSON, default=list)
    information_set_id: Mapped[Optional[str]] = mapped_column(ForeignKey("information_sets.id"))
    at_time: Mapped[Optional[str]] = mapped_column(String)
    place_ref: Mapped[Optional[str]] = mapped_column(String)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class CausalRelation(Base, TimestampMixin):
    __tablename__ = "causal_relations"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    cause_ref: Mapped[str] = mapped_column(String, nullable=False, index=True)
    effect_ref: Mapped[str] = mapped_column(String, nullable=False, index=True)
    causal_type: Mapped[Optional[str]] = mapped_column(String)
    lag: Mapped[Optional[str]] = mapped_column(String)
    mechanism: Mapped[Optional[str]] = mapped_column(Text)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    counterevidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class FeedbackLoop(Base, TimestampMixin):
    __tablename__ = "feedback_loops"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    causal_relation_ids: Mapped[list] = mapped_column(JSON, default=list)
    loop_type: Mapped[Optional[str]] = mapped_column(String)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Shock(Base, TimestampMixin):
    __tablename__ = "shocks"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    shock_type: Mapped[Optional[str]] = mapped_column(String)
    at_time: Mapped[Optional[str]] = mapped_column(String)
    place_ref: Mapped[Optional[str]] = mapped_column(String)
    magnitude_json: Mapped[dict] = mapped_column(JSON, default=dict)
    propagation_json: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class Scenario(Base, TimestampMixin):
    __tablename__ = "scenarios"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    scenario_type: Mapped[Optional[str]] = mapped_column(String)
    base_state_ref: Mapped[Optional[str]] = mapped_column(String)
    intervention_json: Mapped[dict] = mapped_column(JSON, default=dict)
    assumptions_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="RESERVED")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class HistoricalMemory(Base, TimestampMixin):
    """Structured, evidence-linked memory at four time scales. Deliberately not
    a free-text summary: state changes, disputes, coverage and uncertainty are
    separate fields."""
    __tablename__ = "historical_memories"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    memory_level: Mapped[str] = mapped_column(String, nullable=False, index=True)
    valid_time_start: Mapped[Optional[str]] = mapped_column(String, index=True)
    valid_time_end: Mapped[Optional[str]] = mapped_column(String)
    place_ref: Mapped[Optional[str]] = mapped_column(String)
    group_ref: Mapped[Optional[str]] = mapped_column(String)
    state_changes_json: Mapped[list] = mapped_column(JSON, default=list)
    persistent_effects_json: Mapped[list] = mapped_column(JSON, default=list)
    unresolved_disputes_json: Mapped[list] = mapped_column(JSON, default=list)
    source_coverage_json: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    uncertainty_json: Mapped[dict] = mapped_column(JSON, default=dict)
    dependency_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    generated_by: Mapped[Optional[str]] = mapped_column(String)
    version: Mapped[Optional[str]] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="RESERVED")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)


class AlternativeExplanation(Base, TimestampMixin):
    __tablename__ = "alternative_explanations"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    subject_ref: Mapped[str] = mapped_column(String, nullable=False, index=True)
    statement: Mapped[str] = mapped_column(Text)
    hypothesis_id: Mapped[Optional[str]] = mapped_column(ForeignKey("hypotheses.id"))
    supporting_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    contradicting_refs_json: Mapped[list] = mapped_column(JSON, default=list)
    falsification_conditions_json: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String, default="OPEN")
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)



# --------------------------------------------------------------------------- #
# PHASE L1: multi-library registry (Owner decision 2026-10-12)
# A Library is an identity, not a path: the row is keyed by library_id and the
# root is a mutable attribute that may be re-pointed (update_root) without
# creating a second logical library.  WorkspaceComponent above is left in place
# as superseded bookkeeping -- reusing its "component" semantics would have made
# "role" and "component" two words for one thing, and they are not.
# --------------------------------------------------------------------------- #
class Library(Base, TimestampMixin):
    __tablename__ = "libraries"
    library_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    root_path: Mapped[str] = mapped_column(String, nullable=False)
    library_type: Mapped[str] = mapped_column(String, nullable=False)
    read_only: Mapped[bool] = mapped_column(Boolean, default=False)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, default="ONLINE")
    availability_reason: Mapped[Optional[str]] = mapped_column(Text)
    marker_schema_version: Mapped[str] = mapped_column(String, default="0001")
    volume_fingerprint: Mapped[Optional[str]] = mapped_column(String)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    __table_args__ = (Index("ix_libraries_type_status", "library_type", "status"),)


class ProjectLibraryBinding(Base):
    """Which libraries a project uses, and in which role.

    The 'exactly one writable PRIMARY per project' rule is enforced in the
    service layer (hcis.storage.libraries) because SQLite cannot express
    'partial unique where read_only = 0' portably here.
    """
    __tablename__ = "project_library_bindings"
    project_id: Mapped[str] = mapped_column(String, primary_key=True)
    library_id: Mapped[str] = mapped_column(ForeignKey("libraries.library_id"),
                                            primary_key=True)
    role: Mapped[str] = mapped_column(String, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    bound_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    __table_args__ = (Index("ix_binding_project_role", "project_id", "role"),)


LIBRARY_TABLES = [Library, ProjectLibraryBinding]


# --------------------------------------------------------------------------- #
# PHASE L2: content blob vs physical location.  The locked ``source_versions``
# table keeps its columns (it is Level-A), but it stops being the place a byte
# location is *decided*: a blob is the immutable byte identity, and a location is
# one library's copy of it.  Same SHA256 in two libraries is one blob, two rows
# here.  ``relative_path`` is deliberately the only locator stored: the absolute
# path is always Library.root_path joined with it, so a moved drive changes one
# registry row instead of invalidating every recorded source.
# --------------------------------------------------------------------------- #
class ContentBlob(Base, TimestampMixin):
    __tablename__ = "content_blobs"
    blob_id: Mapped[str] = mapped_column(String, primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    media_type: Mapped[Optional[str]] = mapped_column(String)
    origin: Mapped[str] = mapped_column(String, default="USER_SUPPLIED_FILE")
    __table_args__ = (Index("ix_content_blobs_sha", "sha256"),)


class ContentBlobLocation(Base):
    """One library's copy of a blob.  Not the same thing as ``source_locations``,
    which is a citation anchor *inside* a version's text."""
    __tablename__ = "content_blob_locations"
    location_id: Mapped[str] = mapped_column(String, primary_key=True)
    blob_id: Mapped[str] = mapped_column(ForeignKey("content_blobs.blob_id"), index=True)
    library_id: Mapped[str] = mapped_column(ForeignKey("libraries.library_id"), index=True)
    relative_path: Mapped[str] = mapped_column(Text, nullable=False)
    availability_status: Mapped[str] = mapped_column(String, default="ONLINE")
    read_only: Mapped[bool] = mapped_column(Boolean, default=False)
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    unavailability_reason: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    __table_args__ = (
        UniqueConstraint("blob_id", "library_id", "relative_path",
                         name="uq_blob_library_relative_path"),
        Index("ix_blob_location_library_status", "library_id", "availability_status"),
    )


VAULT_TABLES = [ContentBlob, ContentBlobLocation]
LOCATION_STATUSES = ("ONLINE", "OFFLINE", "READ_ONLY", "UNAVAILABLE", "DEGRADED")
# Only these library roles may hold original source bytes; a DERIVED library is
# by definition re-computable and must never be the last copy of a source.
ORIGINAL_LIBRARY_ROLES = ("PRIMARY", "SOURCE", "ARCHIVE")

FUTURE_HOOK_TABLES = [
    WorldState, InformationSet, Belief, Decision, CausalRelation,
    FeedbackLoop, Shock, Scenario, HistoricalMemory, AlternativeExplanation,
]
