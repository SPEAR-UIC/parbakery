"""parbake_v2/tests/test_suggestions.py - tests for the expert's hints (suggestions.py)

Authors: Melanie Cornelius
"""

import pandas
import pytest

from collection import combine_column
from measuring import ColumnSummary
from suggestions import suggest, time_format


def collection_of(**columns):
    """Return a one-file summarize_collection() result for columns given as value lists."""
    measurements = {}
    for name, values in columns.items():
        summary = ColumnSummary(name, 0)
        summary.add_batch(pandas.Series([str(value) for value in values], dtype=str))
        measurements[name] = combine_column([summary.as_dict(256)])
    return {"columns": list(columns), "measurements": measurements, "identifiers": {}}


def kinds(suggestions, name, kind):
    """Return the suggestions of one kind for one column."""
    return [each for each in suggestions.get(name, []) if each["suggest"] == kind]


@pytest.mark.parametrize("values, expected", [
    (["true", "no", "Y"], "boolean"),
    (["1", "-2", "30"], "integer"),
    (["1", "2.5"], "float"),
    (["2024-05-02", "2024-05-03"], "date"),
    (["2024-05-02 01:00:00", "2024-05-02T02:00:00Z"], "datetime"),
    (["a", "1"], "text"),
])
def test_the_type_is_the_first_that_covers_every_value(values, expected):
    found = kinds(suggest(collection_of(c=values)), "c", "data_type")
    assert [each["value"] for each in found] == [expected]


@pytest.mark.parametrize("values, expected", [
    (["2024-05-02 01:00:00", "2024-05-03 02:30:00"], "%Y-%m-%d %H:%M:%S"),
    (["2024-05-02T01:00:00Z"], "%Y-%m-%dT%H:%M:%S%z"),
    (["2024-05-02"], "%Y-%m-%d"),
])
def test_a_time_column_gets_its_format(values, expected):
    found = kinds(suggest(collection_of(c=values)), "c", "time_format")
    assert [each["value"] for each in found] == [expected]


def test_day_and_month_order_is_questioned_only_when_it_can_swap():
    column = combine_column([ColumnSummary("c", 0).as_dict(256)])
    column.update(rows_seen=2, empty_count=0, date_count=2, date_time_count=0,
                  values=[{"value": "03/04/2024", "count": 1}, {"value": "05/06/2024", "count": 1}])
    assert "check day and month order" in time_format(column)["reason"]
    column.update(values=[{"value": "2024-03-04", "count": 1}, {"value": "2024-05-06", "count": 1}])
    assert "check" not in time_format(column)["reason"]


def test_mixed_time_formats_are_flagged_not_suggested():
    found = suggest(collection_of(c=["2024-05-02 01:00:00", "2024-05-02T02:00:00Z"]))["c"]
    assert not kinds({"c": found}, "c", "time_format")
    assert [each["rule"] for each in found if each["suggest"] == "flag"] == ["mixed-time-formats"]


def test_a_text_column_gets_no_time_format():
    assert not kinds(suggest(collection_of(c=["a", "b"])), "c", "time_format")


def test_an_empty_column_gets_no_type_but_is_flagged():
    found = suggest(collection_of(c=["", ""]))["c"]
    assert [(each["suggest"], each["value"]) for each in found] == [("flag", "empty")]


def test_people_words_in_the_name_suggest_a_role_but_name_alone_does_not():
    found = suggest(collection_of(USERNAME_GENID=[1], MACHINE_NAME=["x"], PROJECT=["p"]))
    assert kinds(found, "USERNAME_GENID", "role")
    assert kinds(found, "PROJECT", "role")
    assert not kinds(found, "MACHINE_NAME", "role")
    assert kinds(found, "USERNAME_GENID", "anonymization")[0]["rule"] == "genid-name"


def test_few_values_used_often_suggest_a_decoding_table():
    found = suggest(collection_of(code=["0", "1", "137"] * 10, rare=["a", "b", "c"]))
    assert kinds(found, "code", "enumeration")[0]["value"] == ["0", "1", "137"]
    assert not kinds(found, "rare", "enumeration")


def test_a_coded_name_allows_a_longer_table():
    many = [str(code) for code in range(101)] * 10
    found = suggest(collection_of(EXIT_STATUS=many, CORES_USED=many))
    assert kinds(found, "EXIT_STATUS", "enumeration")[0]["rule"] == "coded-name"
    assert not kinds(found, "CORES_USED", "enumeration")


def test_a_constant_is_flagged_not_suggested_as_a_table():
    found = suggest(collection_of(c=["0"] * 100))
    assert not kinds(found, "c", "enumeration")
    assert kinds(found, "c", "flag")[0]["value"] == "constant"


def test_a_no_value_number_at_an_extreme_is_a_sentinel():
    found = suggest(collection_of(gpus=["-1", "0", "4"], watts=["-5", "10"], text=["NA", "x"]))
    assert [each["value"] for each in kinds(found, "gpus", "sentinel")] == ["-1"]
    assert not kinds(found, "watts", "sentinel")
    assert len(kinds(suggest(collection_of(c=["-1", "-1"])), "c", "sentinel")) == 1
    assert kinds(found, "text", "sentinel")[0]["rule"] == "null-like-text"


def test_identifier_check_results_become_suggestions():
    summary = collection_of(USER=["alice"])
    summary["identifiers"] = {"USER": {"matched_words": ["user"],
                                       "verdicts": {"letters": ["a.csv", "b.csv"]}}}
    found = kinds(suggest(summary), "USER", "anonymization")
    assert found == [{"suggest": "anonymization", "value": "letters",
                      "rule": "identifier-check", "reason": "in 2 file(s)"}]

