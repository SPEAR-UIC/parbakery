"""parbake_v2/tests/test_readiness.py - tests for AIDRIN readiness entries (readiness.py)

Authors: Melanie Cornelius
"""

import json
import stat
import sys
from pathlib import Path

import pytest

from cardformat import model
from enrich import GROUPS, UNSUPPORTED
from readiness import headline, readiness, threshold_result

# `aidrin list` from AIDRIN 2026.10.1, so GROUPS is checked without installing it.
# Refresh it when the pinned AIDRIN changes.
METRIC_LIST = Path(__file__).parent / "aidrin_metrics.json"


def offered():
    """Return {metric: {required argument}} from the recorded `aidrin list`."""
    listed = json.loads(METRIC_LIST.read_text(encoding="utf-8"))
    return {entry["name"]: set(entry.get("required_args") or [])
            for group in listed.values() for entry in group}


def configured():
    """Return {metric: {required config key}} from GROUPS."""
    return {metric: set(rules.get("needs", {}))
            for group in GROUPS.values() for metric, rules in group["metrics"].items()}

# Every metric 0.5, but k-anonymity reports an error the way AIDRIN does, inside its JSON.
FAKE = f"""#!{sys.executable}
import json, sys
if sys.argv[1] == "--version":
    print("aidrin 0.0-standin")
    sys.exit(0)
config = json.load(open(sys.argv[2]))
results = {{metric: ({{"Error": "too few rows"}} if metric == "k-anonymity" else 0.5)
           for metric in config["metrics"]}}
if "duplicity-by-features" in results:
    results["duplicity-by-features"] = {{"Duplicate count": 1, "Duplicate groups": [{{"USER": 1}}]}}
json.dump(results, open(sys.argv[sys.argv.index("-o") + 1], "w"))
"""


@pytest.fixture
def aidrin(tmp_path):
    """Return the path of the stand-in aidrin."""
    path = tmp_path / "aidrin"
    path.write_text(FAKE)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return str(path)


def entries(tmp_path, aidrin, roles, guidance=()):
    """Return readiness entries for a small file, keyed by metric."""
    data = tmp_path / "jobs.csv"
    data.write_text("USER,EXIT\n1,0\n2,1\n")
    found = readiness(data, roles, list(guidance), 2, "abc", tmp_path / "work", aidrin)
    return {each.name: each for each in found}


def test_every_metric_is_computed_failed_or_not_applicable(tmp_path, aidrin):
    found = entries(tmp_path, aidrin, {"quasi_identifiers": ["USER"]})
    completeness = found["completeness"]
    assert completeness.status == "computed"
    assert completeness.tool == model.Program(name="AIDRIN", version="aidrin 0.0-standin")
    assert (completeness.read_mode, completeness.rows_read, completeness.read_via) == ("full", 2, None)
    assert completeness.file_sha256 == "abc"
    assert (found["k-anonymity"].status, found["k-anonymity"].reason) == ("failed", "too few rows")
    assert found["entropy-risk"].status == "computed"
    assert found["l-diversity"].status == "not applicable"
    assert "sensitive_column" in found["l-diversity"].reason


def test_a_metric_with_no_required_argument_runs_without_roles(tmp_path, aidrin):
    found = entries(tmp_path, aidrin, {})
    assert found["variable-unit-validation"].status == "computed"


def test_row_values_stay_behind(tmp_path, aidrin):
    found = entries(tmp_path, aidrin, {"duplicate_columns": ["USER"]})
    assert found["duplicity-by-features"].value == {"Duplicate count": 1}


def test_a_relative_work_directory_works(tmp_path, aidrin, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("jobs.csv").write_text("USER,EXIT\n1,0\n2,1\n")
    found = readiness(Path("jobs.csv"), {}, [], 2, "abc", Path("work"), aidrin)
    assert next(each for each in found if each.name == "completeness").status == "computed"


def test_a_metric_batch_cannot_run_is_listed_not_applicable_with_why(tmp_path, aidrin):
    found = entries(tmp_path, aidrin, {"outlier_rules": "[]"})
    assert found["outliers-custom"].status == "not applicable"
    assert "batch" in found["outliers-custom"].reason


def test_thresholds_from_the_card_are_applied(tmp_path, aidrin):
    guidance = [model.Guidance(metric="completeness", meaning="m", comparison=">=", threshold=0.9),
                model.Guidance(metric="duplicity", meaning="m")]
    found = entries(tmp_path, aidrin, {}, guidance)
    assert found["completeness"].threshold_result == "outside"
    assert found["duplicity"].threshold_result == "not set"


@pytest.mark.parametrize("metric, payload, expected", [
    ("k-anonymity", {"k-Value": 1, "Description": "d"}, 1),
    ("completeness", {"Completeness scores": {"A": 0.5}, "Overall Completeness": 0.9392}, 0.9392),
    ("duplicity", {"Duplicity scores": {"Overall duplicity of the dataset": 0.0}}, 0.0),
    ("outliers", {"Outlier scores": {"A": 0.01, "B": 0.2, "C": "n/a"}}, 0.2),
    ("class-imbalance", {"Imbalance": 0.3}, None),
    ("whatever", 0.7, 0.7),
    # Shapes taken from AIDRIN 2026.10.1 on the public POLARIS DJC data.
    ("l-diversity", {"l-Value": 1, "Description": "d"}, 1),
    ("t-closeness", {"t-Value": 0.9992, "Description": "d"}, 0.9992),
    ("row-level-completeness", {"Row-Level Completeness (%)": 100.0, "Total rows": 39432}, 100.0),
    ("duplicity-by-features", {"Duplicate count": 0, "Duplicate percentage": 0.0}, 0.0),
    ("feature-coverage-ratio", {"Feature Coverage Ratio (%)": 93.9394, "Threshold": 0.9}, 93.9394),
    ("temporal-completeness", {"Temporal Completeness (%)": 98.7013, "Frequency": "D"}, 98.7013),
    ("class-imbalance", {"Imbalance degree": {"Imbalance Degree score": 34.5974,
                                              "Description": "d"}}, 34.5974),
    ("multiple-attribute-risk", {"Dataset Risk Score": 0.9846, "Description": "d"}, 0.9846),
])
def test_the_headline_is_the_number_a_threshold_compares(metric, payload, expected):
    assert headline(metric, payload) == expected


@pytest.mark.parametrize("value, expected", [
    (0.95, "within"), (0.5, "outside"), ({"a": 1}, "not a single number"), (True, "not a single number")])
def test_threshold_results(value, expected):
    guidance = [model.Guidance(metric="m", comparison=">=", threshold=0.9)]
    assert threshold_result("m", value, guidance) == expected


def test_a_missing_aidrin_fails_each_metric_with_the_reason(tmp_path):
    found = entries(tmp_path, str(tmp_path / "no-such-aidrin"), {})
    assert found["completeness"] == model.Metric(name="completeness", group="quality_baseline",
                                                 status="failed", reason="aidrin not found")


def test_every_metric_aidrin_offers_has_a_group_or_is_named_unsupported():
    assert set(offered()) == set(configured()) | set(UNSUPPORTED)
    assert not set(configured()) & set(UNSUPPORTED)


def test_a_metric_asks_for_exactly_the_arguments_aidrin_requires():
    supported = {metric: needs for metric, needs in offered().items() if metric not in UNSUPPORTED}
    assert supported == configured()
