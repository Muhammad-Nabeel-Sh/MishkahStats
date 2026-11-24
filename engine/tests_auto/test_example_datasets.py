"""Every bundled example dataset is registered with a licence and works in the
analyses it is recommended for (a smoke test of the new ones)."""

import json
import tempfile
from pathlib import Path

import pytest

import r_bridge
from analyzer import TEST_REGISTRY, analyze
from datasets import DatasetManager

REG = json.loads((Path(__file__).resolve().parents[1] / "data" / "datasets.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def manager():
    return DatasetManager(data_dir=tempfile.mkdtemp())


def test_every_bundled_file_has_a_licence_and_known_analyses():
    folder = Path(__file__).resolve().parents[1] / "data" / "datasets"
    licences = (folder / "LICENSES.md").read_text(encoding="utf-8")
    for d in REG["datasets"]:
        if not d.get("file"):
            continue
        assert (folder / d["file"]).exists(), d["id"]
        assert d.get("license"), d["id"]
        assert f"`{d['file']}`" in licences, d["id"]
        for t in d.get("recommended_for", []):
            assert t in TEST_REGISTRY, (d["id"], t)


CASES = [
    ("survey_api_strat", "r_complex_samples", {"weight": "pw", "strata": "stype", "fpc": "fpc", "variables": ["api00"]}),
    ("survey_api_clus1", "r_complex_samples", {"weight": "pw", "psu": "dnum", "fpc": "fpc", "variables": ["api00"]}),
    ("air_passengers", "seasonal_decomposition", {"value": "passengers", "time_col": "t", "period": 12,
                                                  "model": "multiplicative"}),
    ("nile_flow", "spectral_analysis", {"value": "flow", "time_col": "year"}),
    ("warpbreaks", "two_way_anova", {"dv": "breaks", "factor_a": "wool", "factor_b": "tension"}),
    ("psych_diagnoses", "fleiss_kappa", {"variables": [f"rater{i}" for i in range(1, 7)]}),
    ("asah_biomarkers", "roc_criteria", {"dv": "outcome", "score": "s100b", "positive": "Poor"}),
    ("lab_qc_controls", "lab_qc", {"value": "value", "run": "run", "material": "level"}),
    ("reference_interval_alt", "reference_intervals", {"value": "alt", "group": "sex", "age": "age"}),
    ("bearing_life", "life_data", {"time": "hours", "event": "failed", "mode": "mode"}),
    ("lab_method_comparison", "method_comparison", {"col1": "reference", "col2": "new_method", "subject": "sample"}),
]


@pytest.mark.skipif(not r_bridge.r_available(), reason="R runtime not available")
@pytest.mark.parametrize("ds,test_id,params", CASES, ids=[c[0] for c in CASES])
def test_dataset_runs_its_recommended_analysis(manager, ds, test_id, params):
    roles = {r["name"] for r in TEST_REGISTRY[test_id]["spec"]["roles"]}
    params = {k: v for k, v in params.items() if k in roles or k in
              {o["name"] for o in TEST_REGISTRY[test_id]["spec"]["options"]}}
    res = analyze(test_id, ds, params, manager)
    assert res.get("title") != "Error", (ds, test_id, [b.get("content") for b in res.get("blocks", [])][:2])
