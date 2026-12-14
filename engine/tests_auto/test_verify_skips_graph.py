"""verify_project does not try to re-run Graph Builder entries (testId "graph")."""

import project


class _Manager:
    def list_output(self):
        return [{"id": "g1", "title": "Scatter Plot", "testId": "graph", "datasetId": "d1", "params": {}, "result": {}}]


def test_graph_entry_is_skipped():
    def analyze(*_a, **_k):
        raise AssertionError("graph entries must not be re-run")

    report = project.verify_project(_Manager(), analyze)
    assert report["entries"][0]["status"] == "skipped"
    assert report["counts"]["skipped"] == 1
