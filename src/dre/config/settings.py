"""Configuration loading. YAML files under ``config/`` are the single source of defaults.

Resolution order for the config directory:
1. ``DRE_CONFIG_DIR`` environment variable (administrator supplied)
2. ``dre/_config`` bundled in the wheel
3. ``<repo>/config`` for source checkouts

Selected environment overrides (administrative only, never caller-controlled):
``DRE_PROVIDER``, ``DRE_SEARXNG_URL``, ``DRE_CACHE_PATH``, ``DRE_CACHE_ENABLED``.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SchedulingConfig(_Strict):
    max_concurrent_queries: int = Field(4, ge=1, le=64)
    max_concurrent_fetches: int = Field(6, ge=1, le=64)
    max_fetches_per_domain: int = Field(2, ge=1, le=16)
    search_timeout_s: float = Field(4.0, gt=0, le=60)
    static_fetch_timeout_s: float = Field(5.0, gt=0, le=60)
    browser_timeout_s: float = Field(10.0, gt=0, le=120)
    retries: int = Field(1, ge=0, le=3)
    # ADR-0017: per-document wait bound for HTML extraction (the worker thread cannot be killed; the
    # request stops waiting) and a process-wide cap on concurrent extraction threads
    extraction_timeout_s: float = Field(5.0, gt=0, le=60)
    max_concurrent_extractions: int = Field(4, ge=1, le=64)
    backoff_base_s: float = Field(0.2, ge=0, le=5)
    backoff_max_s: float = Field(1.5, ge=0, le=10)


class TelemetryConfig(_Strict):
    redact_queries: bool = True
    log_level: str = "INFO"
    # in-process low-cardinality metrics (ADR-0018); cheap, never exported unless otel is on
    metrics_enabled: bool = True
    # forward metrics to the OpenTelemetry API; the operator configures SDK and exporter
    otel_enabled: bool = False


class AdaptiveSizingConfig(_Strict):
    """Marginal-gain evidence sizing (ADR-0012). Floors are fractions of the top score."""

    enabled: bool = True
    relative_floor: float = Field(0.3, ge=0, le=1)
    coverage_floor: float = Field(0.1, ge=0, le=1)


class CanonicalArchiveConfig(_Strict):
    """Bounded on-disk retention of canonical packets served in compact form (ADR-0015).

    Disabled when ``dir`` is null (default). One sub-directory per access scope; pruned by count
    and age on every write; files are written owner-only. Never served over a network transport.
    """

    dir: str | None = None
    max_packets_per_scope: int = Field(200, ge=1, le=100_000)
    max_age_s: float = Field(86_400, gt=0, le=30 * 86_400)


class RepresentationConfig(_Strict):
    """Model-facing representation (ADR-0015). ``full`` is the canonical packet (default)."""

    default: Literal["full", "compact"] = "full"
    canonical_archive: CanonicalArchiveConfig = Field(default_factory=CanonicalArchiveConfig)


class IsolationConfig(_Strict):
    """Process-isolated extraction (ADR-0021). ``off`` keeps the v0.3 in-process thread path.

    ``process``: worker processes with every limit the platform enforces (see
    ``dre.isolation.limits``). ``strict``: refuse to start unless hard CPU, hard
    memory, the system-call filter (ADR-0025) and a service memory ceiling (ADR-0026) are
    available (Linux only).
    """

    mode: Literal["off", "process", "strict"] = "off"
    workers: int = Field(2, ge=1, le=32)
    memory_mb: int = Field(768, ge=128, le=16384)
    cpu_s_per_document: float = Field(2.0, gt=0, le=60)
    cpu_hard_s_per_worker: int = Field(300, ge=10, le=86_400)
    max_documents_per_worker: int = Field(50, ge=1, le=10_000)
    max_restarts: int = Field(10, ge=1, le=1000)
    restart_window_s: float = Field(60.0, gt=0, le=3600)
    max_output_chars: int = Field(2_000_000, ge=10_000, le=10_000_000)
    # strict only (ADR-0026): "required" refuses to start unless a kernel-enforced service memory
    # ceiling exists (cgroup v2 memory.max, e.g. container --memory or systemd MemoryMax=);
    # "optional" is an explicit operator choice to run strict without one, reported at start
    service_memory_ceiling: Literal["required", "optional"] = "required"
    # strict memory envelope (REG-039, ADR-0033): start-up refuses unless
    # service_reserve + other consumers + IPC buffers + workers x (memory_mb + overhead) + headroom
    # fits under the effective cgroup memory.max; each spawn reserves its worker's share atomically
    service_reserve_mb: int = Field(384, ge=64, le=65536)
    worker_kernel_overhead_mb: int = Field(16, ge=4, le=1024)
    memory_headroom_mb: int = Field(64, ge=16, le=65536)
    # ADR-0032 option 4 / ADR-0034 (opt-in, experimental): run passage scoring and document
    # fingerprinting in supervised stage workers charged to the request CPU ledger. Needs
    # process or strict isolation. Off by default: the production path is unchanged.
    stage_workers: Literal["off", "on"] = "off"
    stage_pool_size: int = Field(2, ge=1, le=16)
    stage_memory_mb: int = Field(512, ge=128, le=16384)
    # ADR-0037 (final integration §7): CPU every stage grant leaves unclaimed, so the bounded
    # cooperative work after a stopped stage (exact-only dedup, finalization) and the supervisor's
    # kill latency fit inside the request allowance. An estimate, not a kernel guarantee. Used
    # only with stage_workers: on.
    stage_cpu_headroom_ms: int = Field(150, ge=0, le=5000)
    # ADR-0035 (opt-in, experimental): parser and stage workers run in a child cgroup with its
    # own memory.max, created inside an operator-delegated cgroup v2 directory. Strict only, so
    # the system-call filter keeps workers from changing or leaving it. Default off.
    worker_cgroup: Literal["off", "delegated"] = "off"
    worker_cgroup_path: str | None = Field(None, max_length=4096)
    worker_cgroup_memory_mb: int | None = Field(None, ge=64, le=1_048_576)

    @model_validator(mode="after")
    def _stage_workers_need_isolation(self) -> IsolationConfig:
        if self.stage_workers == "on" and self.mode == "off":
            raise ValueError("defaults.isolation.stage_workers: on needs mode process or strict")
        return self

    @model_validator(mode="after")
    def _delegated_cgroup_needs_strict(self) -> IsolationConfig:
        if self.worker_cgroup == "delegated":
            if self.mode != "strict":
                raise ValueError(
                    "defaults.isolation.worker_cgroup: delegated needs mode strict (its system-call "
                    "filter keeps workers from changing or leaving their cgroup)"
                )
            if self.service_memory_ceiling != "required":
                raise ValueError(
                    "defaults.isolation.worker_cgroup: delegated needs service_memory_ceiling: "
                    "required (the worker group must fit the admitted strict envelope)"
                )
            if not self.worker_cgroup_path or not self.worker_cgroup_memory_mb:
                raise ValueError(
                    "defaults.isolation.worker_cgroup: delegated needs worker_cgroup_path and "
                    "worker_cgroup_memory_mb"
                )
        return self


class DefaultsConfig(_Strict):
    pipeline_version: str
    schema_version: str
    default_mode: str = "auto"
    default_max_evidence_tokens: int = Field(3000, ge=256, le=8000)
    answer_reserve_tokens: int = Field(0, ge=0)
    safety_margin_ratio: float = Field(0.05, ge=0, le=0.5)
    max_passages_per_source: int = Field(4, ge=1, le=20)
    min_passage_chars: int = Field(40, ge=1)
    max_passage_chars: int = Field(1200, ge=100)
    max_analyzed_chars_per_document: int = Field(200_000, ge=10_000, le=2_000_000)
    adaptive_sizing: AdaptiveSizingConfig = Field(default_factory=AdaptiveSizingConfig)
    scheduling: SchedulingConfig = Field(default_factory=SchedulingConfig)
    telemetry: TelemetryConfig = Field(default_factory=TelemetryConfig)
    representation: RepresentationConfig = Field(default_factory=RepresentationConfig)
    isolation: IsolationConfig = Field(default_factory=IsolationConfig)


class ProfileBudget(_Strict):
    queries: int = Field(ge=1)
    candidates: int = Field(ge=1)
    page_fetches: int = Field(ge=0)
    target_sources_min: int = Field(ge=1)
    target_sources_max: int = Field(ge=1)
    evidence_tokens: int = Field(ge=256)
    rounds: int = Field(ge=1, le=5)
    deadline_s: float = Field(gt=0)
    provider_requests: int = Field(ge=1)
    bytes: int = Field(ge=0)
    browser_calls: int = Field(ge=0)
    # per-request CPU time (ms) charged by extraction and processing stages (REQ-BUD-004, ADR-0017);
    # a cooperative limit: no new work starts once it is spent
    cpu_ms: int = Field(10_000, ge=100)
    # per-request ceiling on ESTIMATED provider spend (USD). Unknown provider cost is never zero
    # (charged providers.unknown_cost_usd), so with the default 0 a provider of unknown cost is
    # refused until the operator declares its cost or raises this ceiling (REQ-BUD-004)
    spend_usd: float = Field(0.0, ge=0, le=100)


class AdminCeilings(_Strict):
    max_evidence_tokens: int = 8000
    max_queries: int = 6
    max_deadline_s: float = 45


class BudgetsConfig(_Strict):
    profiles: dict[str, ProfileBudget]
    admin_ceilings: AdminCeilings = Field(default_factory=AdminCeilings)


class CircuitBreakerConfig(_Strict):
    failure_threshold: int = Field(5, ge=1)
    reset_after_s: float = Field(30, gt=0)


class SearxngConfig(_Strict):
    base_url: str
    categories: str = "general"
    safesearch: int = Field(1, ge=0, le=2)
    rate_limit_per_s: float = Field(5, gt=0)
    circuit_breaker: CircuitBreakerConfig = Field(default_factory=CircuitBreakerConfig)


class FixtureConfig(_Strict):
    corpus_dir: str | None = None


class ProvidersConfig(_Strict):
    default: str = "searxng"
    # conservative estimate charged per request to a provider that does not declare its cost
    unknown_cost_usd: float = Field(0.01, gt=0, le=10)
    searxng: SearxngConfig
    fixture: FixtureConfig = Field(default_factory=FixtureConfig)


class Bm25Config(_Strict):
    k1: float = 1.2
    b: float = 0.75


class RankingConfig(_Strict):
    weights: dict[str, float]
    semantic_enabled: bool = False
    rrf_k: int = 60
    bm25: Bm25Config = Field(default_factory=Bm25Config)
    authority_overrides: dict[str, float] = Field(default_factory=dict)
    primary_source_signal: bool = True
    # ADR-0020 (experimental, default off): document-type cues and citation lineage make a
    # candidate eligible for the reserved fetch slot; the first batch holds that slot back
    authoritative_discovery: bool = False


class CacheConfig(_Strict):
    enabled: bool = True
    sqlite_path: str | None = None
    l1_max_entries: int = Field(2048, ge=0)
    negative_ttl_s: float = Field(60, ge=0)
    # failure-specific TTLs for cached fetch failures (ADR-0009); unknown kinds use negative_ttl_s
    negative_ttl_by_kind: dict[str, float] = Field(default_factory=dict)
    negative_ttl_max_s: float = Field(3600, ge=0)
    # a cached outcome costs the page-fetch budget its original attempts cost (ADR-0009)
    replay_cached_attempt_cost: bool = True
    search_ttl_s: dict[str, float]
    document_ttl_s: dict[str, float]
    document_max_age_s: dict[str, float | None] = Field(default_factory=dict)
    volatile_max_age_s: float = Field(900, ge=0)


class ClientLimitsConfig(_Strict):
    rate_per_minute: float = Field(60, gt=0)
    burst: int = Field(10, ge=1)
    max_concurrent: int = Field(4, ge=1)
    daily_quota: int = Field(2000, ge=1)


class HttpSecurityConfig(_Strict):
    max_request_body_bytes: int = Field(65536, ge=1024, le=1_048_576)
    require_token_for_remote_bind: bool = True
    max_concurrent_total: int = Field(8, ge=1, le=1024)  # research calls across all clients
    client_limits: ClientLimitsConfig = Field(default_factory=ClientLimitsConfig)


class DocumentsConfig(_Strict):
    """Opt-in document formats beyond HTML and plain text (ADR-0022).

    Every format listed here is parsed only in isolated workers, so it requires
    ``defaults.isolation.mode`` ``process`` or ``strict`` (checked when settings load).
    """

    formats: list[Literal["pdf", "docx", "xlsx", "pptx"]] = Field(default_factory=list)
    max_document_bytes: int = Field(10_000_000, ge=1024, le=100_000_000)
    pdf_max_pages: int = Field(200, ge=1, le=5000)
    pdf_max_chars: int = Field(1_000_000, ge=1000, le=2_000_000)
    pdf_max_stream_bytes: int = Field(50_000_000, ge=100_000, le=500_000_000)
    # OOXML ZIP containers (ADR-0023): checked from the central directory before any inflation
    office_max_entries: int = Field(2000, ge=10, le=100_000)
    office_max_total_bytes: int = Field(50_000_000, ge=100_000, le=1_000_000_000)
    office_max_entry_bytes: int = Field(20_000_000, ge=10_000, le=500_000_000)
    office_max_ratio: int = Field(100, ge=5, le=10_000)
    office_max_parts: int = Field(500, ge=1, le=10_000)
    office_max_cells: int = Field(200_000, ge=100, le=5_000_000)


class BrowserConfig(_Strict):
    """Browser rendering admission (REQ-SEC-005, ADR-0029). DRE implements no browser.

    ``enabled`` is refused unless isolation is ``strict`` and a registered adapter passes the
    admission gate in ``dre.security.browser``; no adapter exists in this build, so enabling
    always fails at startup. There is no switch to skip the gate's checks.
    """

    rendering: Literal["disabled", "enabled"] = "disabled"
    adapter: str | None = None


class SecurityConfig(_Strict):
    allowed_schemes: list[str]
    allowed_ports: list[int]
    max_redirects: int = Field(5, ge=0, le=10)
    max_download_bytes: int = Field(ge=1024)
    max_decompressed_bytes: int = Field(ge=1024)
    max_parse_chars: int = Field(ge=1024)
    allowed_content_types: list[str]
    block_private_networks: bool = True
    http: HttpSecurityConfig = Field(default_factory=HttpSecurityConfig)
    documents: DocumentsConfig = Field(default_factory=DocumentsConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)


class Settings(_Strict):
    defaults: DefaultsConfig
    budgets: BudgetsConfig
    providers: ProvidersConfig
    ranking: RankingConfig
    cache: CacheConfig
    security: SecurityConfig
    config_dir: str

    @model_validator(mode="after")
    def _documents_need_isolation(self) -> Settings:
        if self.security.documents.formats and self.defaults.isolation.mode == "off":
            raise ValueError(
                "security.documents.formats requires defaults.isolation.mode process or strict "
                "(document parsers never run in the server process; ADR-0022)"
            )
        return self

    @model_validator(mode="after")
    def _browser_admission(self) -> Settings:
        # configuration-level half of the browser gate (REQ-SEC-005); dre.security.browser.admit
        # repeats these checks and adds adapter checks when the engine is built
        browser = self.security.browser
        budgets = sorted(n for n, p in self.budgets.profiles.items() if p.browser_calls > 0)
        if browser.rendering != "enabled" and budgets:
            raise ValueError(
                f"budget profiles {budgets} allow browser_calls but security.browser.rendering is "
                "disabled (REQ-SEC-005)"
            )
        if browser.rendering == "enabled" and self.defaults.isolation.mode != "strict":
            raise ValueError(
                "security.browser.rendering enabled requires defaults.isolation.mode strict "
                "(REQ-SEC-005, ADR-0029)"
            )
        return self

    def fingerprint(self) -> str:
        """Stable fingerprint of the effective configuration (recorded for reproducibility)."""
        data = self.model_dump(exclude={"config_dir"})
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()[:16]

    def provider_fingerprint(self, provider: str) -> str:
        data: Any = self.providers.model_dump().get(provider, {})
        raw = json.dumps({"provider": provider, "cfg": data}, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _candidate_dirs() -> list[Path]:
    dirs: list[Path] = []
    env = os.environ.get("DRE_CONFIG_DIR")
    if env:
        dirs.append(Path(env))
    here = Path(__file__).resolve()
    dirs.append(here.parent.parent / "_config")  # wheel: dre/_config
    dirs.append(here.parents[3] / "config")  # source checkout: <repo>/config
    return dirs


def find_config_dir() -> Path:
    for d in _candidate_dirs():
        if (d / "defaults.yaml").is_file():
            return d
    raise FileNotFoundError("DRE configuration directory not found; set DRE_CONFIG_DIR")


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} must contain a mapping")
    return data


def load_settings(config_dir: str | Path | None = None, **overrides: Any) -> Settings:
    """Load and validate all configuration files, then apply administrative env overrides."""
    base = Path(config_dir) if config_dir else find_config_dir()
    raw: dict[str, Any] = {
        name: _read_yaml(base / f"{name}.yaml")
        for name in ("defaults", "budgets", "providers", "ranking", "cache", "security")
    }
    if p := os.environ.get("DRE_PROVIDER"):
        raw["providers"]["default"] = p
    if u := os.environ.get("DRE_SEARXNG_URL"):
        raw["providers"]["searxng"]["base_url"] = u
    if c := os.environ.get("DRE_CACHE_PATH"):
        raw["cache"]["sqlite_path"] = c
    if (e := os.environ.get("DRE_CACHE_ENABLED")) is not None:
        raw["cache"]["enabled"] = e.strip().lower() in {"1", "true", "yes", "on"}
    rep = raw["defaults"].setdefault("representation", {}) or {}
    raw["defaults"]["representation"] = rep
    if r := os.environ.get("DRE_REPRESENTATION"):
        rep["default"] = r.strip().lower()
    if a := os.environ.get("DRE_CANONICAL_ARCHIVE_DIR"):
        rep.setdefault("canonical_archive", {})["dir"] = a
    if i := os.environ.get("DRE_ISOLATION"):
        iso = raw["defaults"].setdefault("isolation", {}) or {}
        raw["defaults"]["isolation"] = iso
        iso["mode"] = i.strip().lower()
    if f := os.environ.get("DRE_DOCUMENT_FORMATS"):
        docs = raw["security"].setdefault("documents", {}) or {}
        raw["security"]["documents"] = docs
        docs["formats"] = [x.strip().lower() for x in f.split(",") if x.strip()]
    if o := os.environ.get("DRE_OTEL"):
        tel = raw["defaults"].setdefault("telemetry", {}) or {}
        raw["defaults"]["telemetry"] = tel
        tel["otel_enabled"] = o.strip().lower() in ("1", "true", "yes", "on")
    for dotted, value in overrides.items():
        section, _, key = dotted.partition("__")
        if not key:
            raise ValueError(f"override must be 'section__key': {dotted}")
        raw[section][key] = value
    return Settings(config_dir=str(base), **raw)
