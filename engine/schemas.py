"""Pydantic request models for the engine HTTP API (audit S4).

Every POST/PUT body is validated here instead of being a bare ``dict``.
Fields mirror the shapes the desktop client has always sent, so switching to
these schemas is behavior-preserving (unknown keys are still ignored).
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from finder_schema import (
    DIST_OPTIONS,
    DV_OPTIONS,
    GROUP_OPTIONS,
    IV_OPTIONS,
    OBJECTIVE_SCHEMA,
    RELATION_OPTIONS,
)


# ── datasets ────────────────────────────────────────────────────────────────

class AddColumnRequest(BaseModel):
    name: str = ""
    dtype: str = "VARCHAR"


class CreateCategory(BaseModel):
    code: int
    label: str


class CreateVariable(BaseModel):
    name: str
    label: str = ""
    type: str
    categories: list[CreateCategory] = Field(default_factory=list)


class CreateDatasetRequest(BaseModel):
    name: str = ""
    variables: list[CreateVariable] = Field(default_factory=list)


class UpdateVariablesRequest(BaseModel):
    variables: list[Any] = Field(default_factory=list)


class ReplaceRequest(BaseModel):
    columns: list[Any] = Field(default_factory=list)
    rows: list[Any] = Field(default_factory=list)


class CellsRequest(BaseModel):
    edits: list[Any] = Field(default_factory=list)
    offset: int = 0


class TransformRequest(BaseModel):
    ops: list[Any] = Field(default_factory=list)


class DatasetStateRequest(BaseModel):
    key: str = ""
    value: str = ""


class SqlRequest(BaseModel):
    sql: str = ""


class MergeRequest(BaseModel):
    left: str | None = None
    right: str | None = None
    how: str = "append"
    name: str | None = None
    left_on: str | None = None
    right_on: str | None = None


class PrepPreviewRequest(BaseModel):
    dataset_id: str | None = None
    test_id: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class ImportParserRequest(BaseModel):
    """Placeholder for future /api/datasets/import JSON bodies (unused today)."""


# ── finder ──────────────────────────────────────────────────────────────────

_FINDER_OPTIONS = {
    "dependent_var": DV_OPTIONS,
    "independent_var": IV_OPTIONS,
    "groups": GROUP_OPTIONS,
    "relation": RELATION_OPTIONS,
    "distribution": DIST_OPTIONS,
}


class FinderMatchRequest(BaseModel):
    """Validated answer set for the test-finder wizard.

    ``objective`` is required: without it the matcher would otherwise treat
    every test in the registry as a match.  Criteria are optional so partial
    answer sets remain useful for API clients, but any value that is supplied
    must exist in the wizard vocabulary.
    """

    objective: str = Field(min_length=1)
    dependent_var: str | None = None
    independent_var: str | None = None
    groups: str | None = None
    relation: str | None = None
    distribution: str | None = None
    # Optional refinement option label; the server applies it to the match set
    # so the final recommendation is reproducible outside the browser.
    refinement: str | None = None

    @field_validator("objective")
    @classmethod
    def _known_objective(cls, value: str) -> str:
        if value not in OBJECTIVE_SCHEMA:
            raise ValueError(f"unknown objective: {value!r}")
        return value

    @field_validator("dependent_var", "independent_var", "groups", "relation", "distribution")
    @classmethod
    def _known_option(cls, value: str | None, info) -> str | None:
        if value is None:
            return value
        options = _FINDER_OPTIONS[info.field_name]
        if value not in options:
            raise ValueError(
                f"{info.field_name} must be one of {options}, got {value!r}")
        return value

    @model_validator(mode="after")
    def _apply_fixed(self):
        fixed = OBJECTIVE_SCHEMA[self.objective].get("fixed") or {}
        for field_name, expected in fixed.items():
            actual = getattr(self, field_name)
            if actual is None:
                setattr(self, field_name, expected)
            elif actual != expected:
                raise ValueError(
                    f"{field_name} is fixed to {expected!r} for objective "
                    f"{self.objective!r}")
        return self

    def as_input(self) -> dict[str, Any]:
        """Plain dict for ``finder.find_matching_tests``."""
        return self.model_dump()


# ── calculators ─────────────────────────────────────────────────────────────

class CalculatorRequest(BaseModel):
    """Free-form params accepted by ``calculate()``."""
    model_config = ConfigDict(extra="allow")

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class EffectSizeConvertRequest(BaseModel):
    conversion: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class ObservedEffectRequest(BaseModel):
    dataset_id: str = ""
    dv: str = ""
    group: str = ""
    group1: str | None = None
    group2: str | None = None
    alpha: float = 0.05


# ── study designs ───────────────────────────────────────────────────────────

class BiasChecklistRequest(BaseModel):
    design_id: str = ""
    design_name: str = ""


class StudyDesignComputeRequest(BaseModel):
    design_id: str = ""
    design_name: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class WizardRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


# ── examples / explorers ────────────────────────────────────────────────────

class SummaryRequest(BaseModel):
    test_id: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class ExplorersRequest(BaseModel):
    name: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


# ── analysis ────────────────────────────────────────────────────────────────

class AnalyzeSpec(BaseModel):
    test_id: str | None = None
    dataset_id: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    async_: bool | None = Field(default=None, alias="async")

    model_config = ConfigDict(populate_by_name=True)


# ── graphs ──────────────────────────────────────────────────────────────────

class GraphRenderRequest(BaseModel):
    graph_id: str = ""
    controls: dict[str, Any] = Field(default_factory=dict)
    dataset_id: str | None = None


class GraphBuilderRequest(BaseModel):
    dataset_id: str | None = None
    chart_type: str = ""
    mapping: dict[str, Any] = Field(default_factory=dict)
    opts: dict[str, Any] = Field(default_factory=dict)


class GraphBuilderPreviewRequest(GraphBuilderRequest):
    max_rows: int | None = None


# ── distributions ────────────────────────────────────────────────────────────

class DistributionPlotRequest(BaseModel):
    dist_id: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


class CltRequest(BaseModel):
    source: str = "Uniform"
    params: dict[str, Any] = Field(default_factory=dict)
    n: int = 5
    reps: int = 1000
    bins: int = 40
    show_normal: bool = True
    show_qq: bool = True
    seed: int | None = 42


class OverlayRequest(BaseModel):
    dist1: str = "Normal"
    params1: dict[str, Any] = Field(default_factory=dict)
    dist2: str = "t"
    params2: dict[str, Any] = Field(default_factory=dict)


class SamplingRequest(BaseModel):
    dist: str = "Normal"
    n: int = 500
    bins: int = 40
    params: dict[str, Any] = Field(default_factory=dict)
    seed: int | None = 42


class ProbabilityRequest(BaseModel):
    dist_id: str = ""
    params: dict[str, Any] = Field(default_factory=dict)
    mode: str = "prob"
    value: float = 0.0


class GenerateRequest(BaseModel):
    dist: str = "Normal"
    params: dict[str, Any] = Field(default_factory=dict)
    rows: int = 100
    cols: int = 1
    fixed_seed: bool = True
    seed: int | None = 42
    clamp_min: float | None = None
    clamp_max: float | None = None
    round_decimals: int | None = None
    force_int: bool = False


class PatternedRequest(BaseModel):
    kind: str = "simple"
    values: str = ""
    start: float = 1.0
    end: float = 10.0
    step: float = 1.0
    repeat_each: int = 1
    repeat_sequence: int = 1
    groups: int = 1
    shuffle: bool = False
    seed: int | None = None
    alphabet: str = "ATCG"
    length_min: int = 10
    length_max: int = 10
    count: int = 20
    cols: int = 1
    probs: str = ""
    gc_target: float | None = None
    no_repeat: bool = False
    unique: bool = False
    case: str = "as-is"
    separator: int = 0
    prefix: str = ""
    suffix: str = ""


class FitRequest(BaseModel):
    dataset_id: str = ""
    column: str = ""
    candidates: list[str] = Field(default_factory=list)
    max_rows: int = 5000


# ── meta-analysis (R-backed evidence synthesis) ─────────────────────────────

class MetaConvertRequest(BaseModel):
    measure: str = "GEN"
    data: dict[str, list[Any]] = Field(default_factory=dict)
    level: float = 95
    add: float = 0.0
    yi: list[float] | None = None
    vi: list[float] | None = None
    se: list[float] | None = None


class MetaComputeRequest(MetaConvertRequest):
    analysis: str = "pool"
    model: str = "random"
    method: str = "REML"
    knha: bool = False
    title: str | None = None
    mods: dict[str, list[Any]] | None = None
    alpha: float = 0.05
    power: float = 0.8
    tool: str | None = None
    effect: float | None = None
    n: list[float] | None = None
    # Network meta-analysis ranking: "bad" ranks larger effects first,
    # "good" ranks smaller effects first (netmeta small.values).
    small_values: Literal["good", "bad"] = "bad"


class MetaScriptRequest(MetaComputeRequest):
    pass


class RevmanParseRequest(BaseModel):
    """RevMan CSV text to parse into a study table."""
    csv: str = ""


# ── generic R bridge ────────────────────────────────────────────────────────

class RComputeRequest(BaseModel):
    """Run any registered R action (see ``engine/r_scripts/*.R``)."""
    action: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


# ── reporting ───────────────────────────────────────────────────────────────

class ReportComputeRequest(BaseModel):
    action: str = ""
    params: dict[str, Any] = Field(default_factory=dict)


# ── user scripting (Python console; R lands next) ───────────────────────────

class ScriptRunRequest(BaseModel):
    language: str = "python"
    source: str = ""
    dataset_id: str | None = None
    datasets: list[str] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)
    timeout: float | None = None
    seed: int | None = None
    title: str | None = None
    record: bool = True


class ScriptExportRequest(BaseModel):
    source: str = ""
    language: str = "python"
    filename: str | None = None


class BatchRequest(BaseModel):
    """Run a list of recipes (see ``engine/recipes.py``) sequentially."""

    recipes: list[dict[str, Any]] = Field(default_factory=list)
    stop_on_error: bool = False
    timeout: float | None = None
    record: bool = True


class RunsBatchRequest(BaseModel):
    """Re-run selected run-history records as a batch."""

    run_ids: list[str] = Field(default_factory=list)
    stop_on_error: bool = False
    timeout: float | None = None


class PipelineRequest(BaseModel):
    """A saved pipeline: a starting dataset plus ordered steps."""

    id: str | None = None
    name: str = "Pipeline"
    dataset_id: str | None = None
    steps: list[dict[str, Any]] = Field(default_factory=list)


class ScheduleRequest(BaseModel):
    """Interval-based automation for a pipeline or an inline recipe/batch."""

    id: str | None = None
    name: str = "Schedule"
    kind: str = "pipeline"
    ref_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    interval_minutes: int = 60
    enabled: bool = True