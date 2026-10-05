"""Per-column measurements, accumulated one batch at a time.

Nothing grows with the file except the tracked-value table, which has a
ceiling, so a file of any size is described in one pass.
"""

import numpy
import pandas

from settings import (
    DEFAULT_VALUES_SHOWN,
    DEFAULT_VALUES_TRACKED,
    NULL_LIKE_TEXT,
    SINGLE_VALUE_THRESHOLD,
)

# The accumulator, saved whole by checkpoints: resuming continues the same
# totals rather than merging two, so a resumed read matches a straight one.
STATE_FIELDS = (
    "rows_seen", "empty_count", "null_like_text_count", "value_counts",
    "stopped_tracking_new_values", "shortest_value_length", "longest_value_length",
    "number_count", "not_a_number_count", "smallest_number", "largest_number",
)


def is_all_empty(rows_seen, empty_count):
    return rows_seen > 0 and empty_count == rows_seen


def holds_one_value(rows_seen, commonest_count):
    """One value covers all rows but a small margin, blanks included."""
    return rows_seen > 0 and commonest_count / rows_seen >= SINGLE_VALUE_THRESHOLD


def quiet_columns(columns):
    """(empty, constant) column names, from as_dict() measurements by name."""
    empty = [name for name, column in columns.items() if column["is_all_empty"]]
    constant = [name for name, column in columns.items()
                if column["holds_one_value"] and not column["is_all_empty"]]
    return empty, constant


def widen(low, high, new_low, new_high):
    if low is None:
        return new_low, new_high
    return min(low, new_low), max(high, new_high)


class ColumnSummary:

    def __init__(self, column_name, position, values_tracked=DEFAULT_VALUES_TRACKED):
        self.column_name = column_name
        self.position = position
        self.values_tracked = values_tracked

        self.rows_seen = 0
        self.empty_count = 0
        self.null_like_text_count = 0
        # Stops taking new values when full, but keeps counting the ones it
        # has, so common values stay exact and the distinct count is a floor.
        self.value_counts = {}
        self.stopped_tracking_new_values = False
        self.shortest_value_length = None
        self.longest_value_length = None
        # Kept even when some values are not numbers; not_a_number_count says
        # how far to trust them.
        self.number_count = 0
        self.not_a_number_count = 0
        self.smallest_number = None
        self.largest_number = None

    def add_batch(self, values):
        self.rows_seen += len(values)
        is_empty = values == ""
        self.empty_count += int(is_empty.sum())
        filled_in = values[~is_empty]
        if filled_in.empty:
            return

        self.null_like_text_count += int(filled_in.str.lower().isin(NULL_LIKE_TEXT).sum())

        lengths = filled_in.str.len()
        self.shortest_value_length, self.longest_value_length = widen(
            self.shortest_value_length, self.longest_value_length,
            int(lengths.min()), int(lengths.max()))

        for value, count in filled_in.value_counts().items():
            if value in self.value_counts:
                self.value_counts[value] += int(count)
            elif len(self.value_counts) < self.values_tracked:
                self.value_counts[value] = int(count)
            else:
                self.stopped_tracking_new_values = True

        # to_numeric reads "nan" and "inf" as floats; isfinite drops both, so
        # the words are not counted as numbers and "inf" is never the largest.
        as_numbers = pandas.to_numeric(filled_in, errors="coerce")
        numbers = as_numbers[numpy.isfinite(as_numbers)]
        self.number_count += len(numbers)
        self.not_a_number_count += len(filled_in) - len(numbers)
        if not numbers.empty:
            self.smallest_number, self.largest_number = widen(
                self.smallest_number, self.largest_number,
                float(numbers.min()), float(numbers.max()))

    @property
    def filled_in_count(self):
        return self.rows_seen - self.empty_count

    @property
    def distinct_count(self):
        return len(self.value_counts)

    @property
    def is_all_numbers(self):
        return self.filled_in_count > 0 and self.not_a_number_count == 0

    @property
    def is_all_empty(self):
        return is_all_empty(self.rows_seen, self.empty_count)

    @property
    def single_value_share(self):
        """The commonest value's share of ALL rows: a half-blank column of one
        value scores 0.5, since it is mostly empty, not constant."""
        if not self.rows_seen or not self.value_counts:
            return 0.0
        return self.most_common(1)[0][1] / self.rows_seen

    @property
    def holds_one_value(self):
        return self.single_value_share >= SINGLE_VALUE_THRESHOLD

    def most_common(self, how_many):
        # Ties broken by value, so reruns agree. Counter breaks them by
        # insertion order, which depends on batch order.
        return sorted(self.value_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:how_many]

    def share_covered_by(self, values_and_counts):
        """Share of filled-in rows these values cover: whether a list describes
        the column or samples a long tail."""
        if not self.filled_in_count:
            return 0.0
        return sum(count for _, count in values_and_counts) / self.filled_in_count

    def state(self):
        state = {name: getattr(self, name) for name in STATE_FIELDS}
        state["value_counts"] = dict(self.value_counts)
        return state

    @classmethod
    def from_state(cls, column_name, position, state, values_tracked=DEFAULT_VALUES_TRACKED):
        summary = cls(column_name, position, values_tracked)
        for name in STATE_FIELDS:
            setattr(summary, name, state[name])
        summary.value_counts = dict(state["value_counts"])
        return summary

    def as_dict(self, values_shown=DEFAULT_VALUES_SHOWN):
        summary = {
            "position": self.position,
            "rows_seen": self.rows_seen,
            "empty_count": self.empty_count,
            "null_like_text_count": self.null_like_text_count,
            "distinct_count": self.distinct_count,
            "distinct_count_is_at_least": self.stopped_tracking_new_values,
            "shortest_value_length": self.shortest_value_length,
            "longest_value_length": self.longest_value_length,
            "most_common_values": [{"value": value, "count": count}
                                   for value, count in self.most_common(values_shown)],
            "number_count": self.number_count,
            "not_a_number_count": self.not_a_number_count,
            "is_all_numbers": self.is_all_numbers,
            "is_all_empty": self.is_all_empty,
            "holds_one_value": self.holds_one_value,
            "single_value_share": round(self.single_value_share, 4),
        }
        if self.number_count:
            summary["smallest_number"] = self.smallest_number
            summary["largest_number"] = self.largest_number
        return summary
