"""Tests for the R console: the ``run_script`` action and the R SDK."""

import pandas as pd
import pytest

import r_bridge
import script_runner
from datasets import DatasetManager
from script_examples import EXAMPLES

R_EXAMPLES = [e for e in EXAMPLES if e.get("language") == "r"]

pytestmark = pytest.mark.skipif(
    not r_bridge.r_available(), reason="R runtime unavailable"
)


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    return DatasetManager(data_dir=str(tmp_path_factory.mktemp("rscripts")))


@pytest.mark.parametrize("example", R_EXAMPLES, ids=[e["id"] for e in R_EXAMPLES])
def test_r_example_runs(example, manager):
    env = script_runner.run(
        example["source"],
        datasets_manager=manager,
        dataset_id=example.get("dataset"),
        language="r",
        timeout=150,
    )
    assert env["ok"], (example["id"], env.get("error"), env.get("traceback"))
    assert env["blocks"], example["id"]
    assert not [b for b in env["blocks"] if b["type"] == "error"], example["id"]


def test_r_blocks_figures_and_save(manager):
    did = manager.register_dataframe(
        pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "g": ["a", "a", "b", "b"]}),
        "r_demo",
    )
    src = '''
sd_table(data, title = "All rows")
sd_figure(ggplot2::ggplot(data, ggplot2::aes(x, fill = g)) +
          ggplot2::geom_histogram(bins = 3), title = "Hist")
sd_plot({ plot(data$x, type = "b") }, title = "Base")
sd_save("r_out", data)
cat("done\\n")
'''
    env = script_runner.run(
        src, datasets_manager=manager, dataset_id=did, language="r", timeout=150
    )
    assert env["ok"], (env.get("error"), env.get("traceback"))
    types = [b["type"] for b in env["blocks"]]
    assert "table" in types
    assert types.count("image") == 2
    assert "done" in env["stdout"]
    assert env["saved_datasets"], env
    saved_id = env["saved_datasets"][0]["dataset_id"]
    assert any(d["id"] == saved_id for d in manager.list_datasets())


def test_r_error_is_contained(manager):
    env = script_runner.run(
        "stop('boom')", datasets_manager=manager, language="r", timeout=60
    )
    assert env["ok"] is False
    assert env["blocks"] and env["blocks"][-1]["type"] == "error"
    assert "boom" in (env["error"] or "")


def test_r_timeout(manager):
    env = script_runner.run(
        "Sys.sleep(30)", datasets_manager=manager, language="r", timeout=2
    )
    assert env["ok"] is False
    assert "timed out" in (env["error"] or "").lower()


def test_r_script_sees_the_case_settings(manager):
    did = manager.register_dataframe(
        pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "w": [1, 2, 1, 3]}), "r_settings")
    manager.set_state(did, "select", "x > 1.5")
    manager.set_state(did, "weight", "w")
    env = script_runner.run(
        "cat(case_settings$select, case_settings$weight, sum(unlist(case_settings$selected)))",
        datasets_manager=manager, dataset_id=did, language="r", timeout=60)
    assert env["ok"], env.get("error")
    assert env["stdout"].split() == ["x", ">", "1.5", "w", "3"]
