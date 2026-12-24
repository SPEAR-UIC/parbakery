"""parbake_v2/tests/test_value_shapes.py - tests for whole-number, true/false and date counts (measuring.py)

Authors: Melanie Cornelius
"""

import pandas
import pytest

from checkpoints import CheckpointStore
from collection import combine_column
from describe_csv import describe_csv
from measuring import ColumnSummary


def measured(values, batch_rows=None):
    """Return as_dict() measurements of one column holding values."""
    summary = ColumnSummary("c", 0)
    step = batch_rows or len(values) or 1
    for start in range(0, len(values), step):
        summary.add_batch(pandas.Series(values[start:start + step], dtype=str))
    return summary.as_dict()


def test_whole_numbers_are_counted_apart_from_numbers():
    column = measured(["1", "-7", "3600.0", "1e3", "x"])
    assert column["number_count"] == 4
    assert column["whole_number_count"] == 2


def test_true_false_words_are_counted_without_case():
    assert measured(["true", "FALSE", "Yes", "n", "1", "on"])["true_false_count"] == 4


def test_dates_and_date_times_are_counted_apart():
    column = measured(["2024-05-02", "2024-05-02 13:04:05", "2024-05-02T13:04:05Z", "x"])
    assert column["date_count"] == 1
    assert column["date_time_count"] == 2


def test_the_date_range_is_kept_in_utc():
    column = measured(["2024-05-02 10:00:00", "2023-01-01", "2024-05-02T09:00:00-05:00", "x"])
    assert (column["earliest_date"], column["latest_date"]) == (
        "2023-01-01T00:00:00+00:00", "2024-05-02T14:00:00+00:00")


@pytest.mark.parametrize("value", ["2024-13-02", "2023-02-29", "2024-05-02 25:00:00", "02/05/2024"])
def test_impossible_or_ambiguous_dates_are_not_counted(value):
    column = measured([value])
    assert column["date_count"] + column["date_time_count"] == 0


def test_counts_do_not_depend_on_batch_boundaries():
    values = ["2024-05-02", "1", "true", "2.5", "x", "2024-05-02 10:00:00"] * 30
    assert measured(values, batch_rows=7) == measured(values, batch_rows=13) == measured(values)


def test_checkpoints_carry_the_new_counts(tmp_path):
    path = tmp_path / "times.csv"
    path.write_text("when,flag\n" + "".join(
        f"2024-05-{1 + n % 28:02d} 10:00:00,{'yes' if n % 2 else 'no'}\n" for n in range(3000)))
    straight = describe_csv(path, batch_size=200)
    store = CheckpointStore(tmp_path / "cp", enabled=True, every_rows=500)

    class Interrupted(Exception):
        """Raised to simulate a kill."""

    def stop_once_saved(rows, seconds):
        """Raise Interrupted once a checkpoint exists."""
        if store.outstanding():
            raise Interrupted()

    with pytest.raises(Interrupted):
        describe_csv(path, batch_size=200, checkpoints=store, on_progress=stop_once_saved)
    resumed = describe_csv(path, batch_size=200, checkpoints=store)
    assert resumed["file"]["resumed_from_row"]
    assert resumed["columns"] == straight["columns"]
    assert resumed["columns"]["when"]["date_time_count"] == 3000


def test_a_collection_sums_the_new_counts():
    combined = combine_column([measured(["1", "2024-05-02", "yes"]),
                               measured(["2", "2024-05-03 01:00:00"])])
    assert combined["whole_number_count"] == 2
    assert combined["true_false_count"] == 1
    assert (combined["date_count"], combined["date_time_count"]) == (1, 1)
