"""Pydantic schema for the study-design content store.

Single source of truth: ``engine/data/study_designs.json``.
All 30 design records are validated against these models at load time so
content errors surface immediately instead of at render time.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Section sub-models
# ---------------------------------------------------------------------------


class BiasEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    risk: str = "N/A"
    detail: str = ""

    @field_validator("risk")
    @classmethod
    def _valid_risk(cls, v: str) -> str:
        allowed = {"Very High", "High", "Moderate", "Low", "N/A"}
        if v not in allowed:
            raise ValueError(f"Unknown bias risk level: {v!r}")
        return v


class ReportingGuideline(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = ""
    url: str = ""
    key_items: List[str] = Field(default_factory=list)


class DesignSections(BaseModel):
    model_config = ConfigDict(extra="allow")

    definition: str = ""
    when_to_use: str = ""
    causal_inference: str = ""
    assumptions: List[str] = Field(default_factory=list)
    statistical_considerations: str = ""
    software_notes: str = ""
    worked_example: str = ""
    pitfalls: List[str] = Field(default_factory=list)
    further_reading: List[str] = Field(default_factory=list)
    reporting_guideline: Optional[ReportingGuideline] = None
    bias_profile: Dict[str, BiasEntry] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Structured design attributes (drive the design wizard)
# ---------------------------------------------------------------------------


class DesignAttributes(BaseModel):
    """Structured attributes used by the design wizard.

    ``None`` means "not applicable / not characterized" — such criteria are
    skipped when scoring, so reviews and modeling designs are never
    penalised for criteria that don't apply to them.
    """

    model_config = ConfigDict(extra="allow")

    intervention: Optional[bool] = None
    randomized: Optional[bool] = None
    timeline: Optional[str] = None  # prospective | retrospective | cross_sectional
    comparison: Optional[str] = None  # control_group | own_control | single_arm
    outcome_rare: Optional[bool] = None
    unit: Optional[str] = None  # individual | cluster


# ---------------------------------------------------------------------------
# Design record
# ---------------------------------------------------------------------------


class DesignRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str
    icon: str = ""
    aliases: List[str] = Field(default_factory=list)
    evidence_pyramid: int = Field(ge=1, le=5)
    sections: DesignSections
    attributes: DesignAttributes = Field(default_factory=DesignAttributes)

    @field_validator("id")
    @classmethod
    def _slug_shape(cls, v: str) -> str:
        if not v or " " in v:
            raise ValueError(f"Design id must be a slug without spaces: {v!r}")
        return v


# ---------------------------------------------------------------------------
# Store access
# ---------------------------------------------------------------------------

_STORE_PATH = os.path.join(os.path.dirname(__file__), "data", "study_designs.json")

_cache: Optional[List[DesignRecord]] = None


def _records_raw() -> List[Dict[str, Any]]:
    with open(_STORE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_records(use_cache: bool = True) -> List[DesignRecord]:
    """Load and validate all design records from the canonical store."""
    global _cache
    if use_cache and _cache is not None:
        return _cache
    records = [DesignRecord.model_validate(r) for r in _records_raw()]
    ids = [r.id for r in records]
    if len(ids) != len(set(ids)):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ValueError(f"Duplicate design ids in store: {dupes}")
    _cache = records
    return records


def find_by_id(design_id: str) -> Optional[DesignRecord]:
    for r in load_records():
        if r.id == design_id:
            return r
    return None


def find_by_name(name: str) -> Optional[DesignRecord]:
    for r in load_records():
        if r.name == name:
            return r
    return None
