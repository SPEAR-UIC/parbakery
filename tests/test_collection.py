"""parbake_v2/tests/test_collection.py - tests for a collection's schema and combined measurements (collection.py)

Columns are measured by ColumnSummary itself, so the inputs have the real shape.

Authors: Melanie Cornelius
"""

import gzip
import json

import pandas
import pytest

from collection import (
    combine_column,
    combine_identifiers,
    difference_from,
    reference_columns,
    schema_fingerprint,
    single_value,
)
from measuring import ColumnSummary
from scan import COLLECTION_NAME, scan_directory


def column(values, values_tracked=1000, values_shown=10, batch_rows=None):
    """Return as_dict() measurements of a column holding values, as text."""
    summary = ColumnSummary("c", 0, values_tracked)
    texts = [str(value) for value in values]
    step = batch_rows or len(texts) or 1
    for start in range(0, len(texts), step):
        summary.add_batch(pandas.Series(texts[start:start + step], dtype=str))
    return summary.as_dict(values_shown)


def member(name, columns):
    """Return a (name, measured) pair with only what reference_columns reads."""
    return name, {"file": {"column_names": list(columns)}}


def test_the_fingerprint_depends_on_order_and_on_every_name():
    # Pinned: drafts already written carry fingerprints; the format must not change.
    assert schema_fingerprint(["a", "b"]) == "facdde7abf1e"  # sha256("1:a1:b")[:12]
    assert schema_fingerprint(["a", "b"]) != schema_fingerprint(["b", "a"])
    assert schema_fingerprint(["A", "b"]) != schema_fingerprint(["a", "b"])
    assert len(schema_fingerprint(["a"])) == 12


def test_one_name_cannot_pass_for_two():
    assert schema_fingerprint(["a1:b"]) != schema_fingerprint(["a", "b"])
    assert schema_fingerprint(["a,b"]) != schema_fingerprint(["a", "b"])


def test_the_collection_takes_the_columns_most_files_share():
    members = [member("odd.csv", ["x"]), member("one.csv", ["a", "b"]),
               member("two.csv", ["a", "b"])]
    assert reference_columns(members) == (("a", "b"), 2)


def test_a_tie_goes_to_the_first_file():
    members = [member("first.csv", ["x"]), member("second.csv", ["a"])]
    assert reference_columns(members) == (("x",), 1)


def test_no_members_means_no_columns():
    assert reference_columns([]) == ((), 0)


@pytest.mark.parametrize("columns, expected", [
    (["a", "b", "c"], None),
    (["a", "c"], {"missing": ["b"], "extra": [], "reordered": False}),
    (["a", "b", "c", "d"], {"missing": [], "extra": ["d"], "reordered": False}),
    (["c", "b", "a"], {"missing": [], "extra": [], "reordered": True}),
    (["a", "B", "c"], {"missing": ["b"], "extra": ["B"], "reordered": False}),
])
def test_differences_are_named(columns, expected):
    assert difference_from(("a", "b", "c"), columns) == expected


def test_counts_sum_and_ranges_take_the_extremes():
    combined = combine_column([column(["1", "22", ""]), column(["333", "na", "x"])])
    assert combined["files_seen"] == 2
    assert combined["rows_seen"] == 6
    assert combined["empty_count"] == 1
    assert combined["null_like_text_count"] == 1
    assert combined["number_count"] == 3
    assert combined["not_a_number_count"] == 2
    assert combined["shortest_value_length"] == 1
    assert combined["longest_value_length"] == 3
    assert combined["smallest_number"] == 1
    assert combined["largest_number"] == 333


def test_all_empty_only_when_empty_in_every_file():
    assert combine_column([column(["", ""]), column([""])])["is_all_empty"]
    assert not combine_column([column(["", ""]), column(["x"])])["is_all_empty"]


def test_all_numbers_only_when_numbers_in_every_file():
    assert combine_column([column(["1", "2"]), column(["3", ""])])["is_all_numbers"]
    assert not combine_column([column(["1"]), column(["a"])])["is_all_numbers"]


def test_a_number_range_ignores_files_with_no_numbers():
    combined = combine_column([column(["a", "b"]), column(["5", "9"])])
    assert (combined["smallest_number"], combined["largest_number"]) == (5, 9)


def test_complete_lists_combine_into_exact_counts():
    combined = combine_column([column(["a", "a", "b"]), column(["b", "c"])])
    assert combined["distinct_count"] == 3
    assert not combined["distinct_count_is_at_least"]
    assert combined["values"] == [{"value": "a", "count": 2}, {"value": "b", "count": 2},
                                  {"value": "c", "count": 1}]


def test_a_cut_off_list_makes_the_distinct_count_a_floor():
    # 12 distinct values, 10 shown: the list is not complete.
    combined = combine_column([column(range(12)), column(["x"])])
    assert combined["distinct_count_is_at_least"]
    assert combined["distinct_count"] == 12
    assert "values" not in combined


def test_an_incomplete_column_gets_examples_from_each_file_in_turn():
    combined = combine_column([column(["a1", "a2", "a3"], values_tracked=2),
                               column(["b1", "b2", "b3"], values_tracked=2)])
    values = [entry["value"] for entry in combined["examples"]]
    assert {value[0] for value in values[:2]} == {"a", "b"}
    assert len(values) == len(set(values)) <= 8


def test_examples_put_the_commonest_first_with_exact_counts():
    combined = combine_column([column(["0"] * 5 + ["7"], values_tracked=1),
                               column(["0", "0", "9", "8"], values_tracked=2)])
    assert combined["examples"][0] == {"value": "0", "count": 7, "exact": True}
    assert {"value": "9", "count": 1, "exact": False} in combined["examples"]


def test_a_complete_column_has_values_not_examples():
    assert "examples" not in combine_column([column(["a", "b"])])


def test_a_capped_column_makes_the_distinct_count_a_floor():
    combined = combine_column([column(range(50), values_tracked=20), column(["only"])])
    assert combined["distinct_count_is_at_least"]
    assert combined["distinct_count"] == 20
    assert "values" not in combined


def test_the_floor_counts_values_listed_in_different_files():
    # Each file: 11 distinct, so neither list is complete; the lists share nothing.
    first = column([f"a{n}" for n in range(11)])
    second = column([f"b{n}" for n in range(11)])
    assert combine_column([first, second])["distinct_count"] == 20


def test_the_same_single_value_everywhere_holds_one_value():
    assert single_value([column(["on"] * 200), column(["on"] * 100)]) == (True, "on")


def test_a_different_single_value_per_file_does_not():
    assert single_value([column(["on"] * 100), column(["off"] * 100)]) == (False, None)


def test_one_file_not_constant_means_no_single_value():
    assert single_value([column(["on"] * 1000), column(["x", "y"])]) == (False, None)


def test_no_rows_means_no_single_value():
    assert single_value([column([])]) == (False, None)


def test_identifier_flags_say_which_files_raised_them():
    def flagged(verdict):
        """Return a measured dict with one flagged column."""
        return {"identifiers": {"columns_of_concern": [
            {"column_name": "USER", "matched_words": ["user"], "verdict": verdict}]}}
    combined = combine_identifiers([("a.csv", flagged("letters")),
                                    ("b.csv", flagged("digits")),
                                    ("c.csv", flagged("letters"))])
    assert combined == {"USER": {"matched_words": ["user"],
                                 "verdicts": {"letters": ["a.csv", "c.csv"],
                                              "digits": ["b.csv"]}}}


def test_a_scan_writes_the_collection_and_leaves_out_differing_files(tmp_path):
    directory = tmp_path / "power"
    directory.mkdir()
    (directory / "a.csv").write_text("node,watts\nn1,10\nn2,20\n")
    (directory / "b.csv.gz").write_bytes(gzip.compress(b"node,watts\nn1,30\n"))
    (directory / "odd.csv").write_text("node,volts\nn1,5\n")
    scan_directory(directory, tmp_path / "out", {
        "separator": ",", "preview_rows": 1000, "batch_size": None, "values_tracked": 1000,
        "values_shown": 10, "skip_identifier_check": False}, workers=1)
    summary = json.loads((tmp_path / "out" / "power" / COLLECTION_NAME).read_text())
    assert summary["columns"] == ["node", "watts"]
    assert summary["files_measured"] == 3
    assert summary["files_matching"] == 2
    assert summary["files_differing"] == [
        {"name": "odd.csv", "missing": ["watts"], "extra": ["volts"], "reordered": False}]
    assert summary["measurements"]["watts"]["rows_seen"] == 3
    assert summary["measurements"]["watts"]["largest_number"] == 30
    assert summary["identifier_check_ran"]


def test_a_scan_where_nothing_could_be_read_has_no_columns(tmp_path):
    directory = tmp_path / "broken"
    directory.mkdir()
    (directory / "a.csv.gz").write_bytes(b"not gzip")
    scan_directory(directory, tmp_path / "out", {
        "separator": ",", "preview_rows": 1000, "batch_size": None, "values_tracked": 1000,
        "values_shown": 10, "skip_identifier_check": False}, workers=1)
    summary = json.loads((tmp_path / "out" / "broken" / COLLECTION_NAME).read_text())
    assert summary["columns"] == []
    assert summary["measurements"] == {}
    assert not summary["identifier_check_ran"]
