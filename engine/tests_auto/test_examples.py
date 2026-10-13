"""Every bundled example script must run against its recommended dataset.

These run in-process (no subprocess) for speed; the isolated runner is covered
separately by ``test_scripts.py``. R-backed examples are skipped when no R
runtime is available.
"""

import os

import pytest

os.environ.setdefault("MPLBACKEND", "Agg")

from datasets import DatasetManager
from script_examples import EXAMPLES
from scripting import statsdesk

R_IDS = {"mixed_model", "exploratory_factor", "cox_assumptions", "r_bridge"}


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("examples")))


@pytest.mark.parametrize("example", EXAMPLES, ids=[e["id"] for e in EXAMPLES])
def test_example_runs(example, manager, tmp_path):
    if example.get("language") != "python":
        pytest.skip("R example — covered by test_r_scripts.py")
    if example["id"] in R_IDS:
        import r_bridge

        if not r_bridge.r_available():
            pytest.skip("R runtime unavailable")

    dataset = example.get("dataset")
    df = manager.get_df(dataset) if dataset else None

    statsdesk.reset()
    statsdesk.configure(
        dataset_name=dataset,
        data=df,
        datasets={},
        save_dir=str(tmp_path / "saved"),
    )
    ns = statsdesk.script_namespace()
    statsdesk._script_ns = ns
    exec(compile(example["source"], example["id"], "exec"), ns)
    statsdesk.capture_open_figures()

    blocks = statsdesk.blocks()
    assert blocks, f"{example['id']} produced no output"
    errors = [b["content"] for b in blocks if b["type"] == "error"]
    assert not errors, f"{example['id']}: {errors[0][:300]}"
