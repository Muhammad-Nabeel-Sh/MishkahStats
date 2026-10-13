"""Registry spec integrity: the analyze dialog spreads roles/levels/options, so
every test spec served by ``list_tests()`` must expose all three as arrays."""

from analyzer import list_tests


def test_every_spec_has_array_fields():
    for t in list_tests():
        spec = t.get("spec") or {}
        for key in ("roles", "levels", "options"):
            assert isinstance(spec.get(key), list), (t["id"], key, spec.get(key))


def test_tabulation_specs_normalized():
    by_id = {t["id"]: t for t in list_tests()}
    # These historically omitted `levels`; the API must normalise it to [].
    for tid in ("tab_frequency", "tab_crosstab_2x2", "tab_effect_sizes"):
        assert by_id[tid]["spec"]["levels"] == []
