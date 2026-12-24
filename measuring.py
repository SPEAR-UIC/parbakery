"""parbake_v2/measuring.py - per-column measurements, accumulated batch by batch

Only the tracked-value table grows, up to values_tracked entries.

Authors: Melanie Cornelius
"""

import numpy
import pandas

from settings import (
    DEFAULT_VALUES_SHOWN,
    DEFAULT_VALUES_TRACKED,
    NULL_LIKE_TEXT,
    SINGLE_VALUE_THRESHOLD,
    TRUE_FALSE_TEXT,
)

# Saved whole by checkpoints: a resumed read continues the same totals.
STATE_FIELDS = (
    "rows_seen", "empty_count", "null_like_text_count", "value_counts",
    "stopped_tracking_new_values", "shortest_value_length", "longest_value_length",
    "number_count", "not_a_number_count", "smallest_number", "largest_number",
    "whole_number_count", "true_false_count", "date_count", "date_time_count",
    "earliest_date", "latest_date",
)


def is_all_empty(rows_seen, empty_count):
    """Return whether every row seen is empty."""
    return rows_seen > 0 and empty_count == rows_seen


def widen(low, high, new_low, new_high):
    """Return the range (low, high) widened to include (new_low, new_high)."""
    if low is None:
        return new_low, new_high
    return min(low, new_low), max(high, new_high)


class ColumnSummary:
    """Measurements of one column, built by add_batch()."""

    def __init__(self, column_name, position, values_tracked=DEFAULT_VALUES_TRACKED):
        """Start with zero counts and no values."""
        self.column_name = column_name
        self.position = position
        self.values_tracked = values_tracked

        self.rows_seen = 0
        self.empty_count = 0
        self.null_like_text_count = 0
        # When full, known values still count; distinct_count becomes a floor.
        self.value_counts = {}
        self.stopped_tracking_new_values = False
        self.shortest_value_length = None
        self.longest_value_length = None
        # Kept when some values are not numbers; see not_a_number_count.
        self.number_count = 0
        self.not_a_number_count = 0
        self.smallest_number = None
        self.largest_number = None
        self.whole_number_count = 0
        self.true_false_count = 0
        self.date_count = 0
        self.date_time_count = 0
        # ISO 8601 in UTC, so text order is time order.
        self.earliest_date = None
        self.latest_date = None

    def add_batch(self, values):
        """Add one batch of text values to the measurements."""
        self.rows_seen += len(values)
        is_empty = values == ""
        self.empty_count += int(is_empty.sum())
        filled_in = values[~is_empty]
        if filled_in.empty:
            return

        lowered = filled_in.str.lower()
        self.null_like_text_count += int(lowered.isin(NULL_LIKE_TEXT).sum())
        self.true_false_count += int(lowered.isin(TRUE_FALSE_TEXT).sum())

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

        # to_numeric reads "nan" and "inf" as floats; isfinite drops them.
        as_numbers = pandas.to_numeric(filled_in, errors="coerce")
        is_number = numpy.isfinite(as_numbers)
        numbers = as_numbers[is_number]
        self.number_count += len(numbers)
        # "4.0" and "1e3" are numbers but not whole.
        self.whole_number_count += int(
            filled_in[is_number].str.lstrip("+-").str.isdigit().sum())
        self.count_dates(filled_in[~is_number])
        self.not_a_number_count += len(filled_in) - len(numbers)
        if not numbers.empty:
            self.smallest_number, self.largest_number = widen(
                self.smallest_number, self.largest_number,
                float(numbers.min()), float(numbers.max()))

    def count_dates(self, text):
        """Count ISO 8601 dates and date-times among non-numbers, by pandas' strict parse."""
        dashed = text[text.str.contains("-", regex=False)]
        if dashed.empty:
            return
        parsed = pandas.to_datetime(dashed, format="ISO8601", errors="coerce", utc=True)
        is_date = parsed.notna()
        has_time = dashed.str.contains(":", regex=False)
        if is_date.any():
            self.earliest_date, self.latest_date = widen(
                self.earliest_date, self.latest_date,
                parsed.min().isoformat(), parsed.max().isoformat())
        self.date_count += int((is_date & ~has_time).sum())
        self.date_time_count += int((is_date & has_time).sum())

    @property
    def filled_in_count(self):
        """Return the count of non-empty rows."""
        return self.rows_seen - self.empty_count

    @property
    def distinct_count(self):
        """Return the count of tracked distinct values."""
        return len(self.value_counts)

    @property
    def is_all_numbers(self):
        """Return whether every non-empty value is a number."""
        return self.filled_in_count > 0 and self.not_a_number_count == 0

    @property
    def is_all_empty(self):
        """Return whether every row is empty."""
        return is_all_empty(self.rows_seen, self.empty_count)

    @property
    def single_value_share(self):
        """Return the commonest value's share of all rows, blanks included."""
        if not self.rows_seen or not self.value_counts:
            return 0.0
        return self.most_common(1)[0][1] / self.rows_seen

    @property
    def holds_one_value(self):
        """Return whether one value covers at least SINGLE_VALUE_THRESHOLD of rows."""
        return self.single_value_share >= SINGLE_VALUE_THRESHOLD

    def most_common(self, how_many):
        """Return the how_many commonest (value, count) pairs, ties by value."""
        # Not Counter: it breaks ties by insertion order, which depends on batch order.
        return sorted(self.value_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:how_many]

    def share_covered_by(self, values_and_counts):
        """Return the share of filled-in rows that these (value, count) pairs cover."""
        if not self.filled_in_count:
            return 0.0
        return sum(count for _, count in values_and_counts) / self.filled_in_count

    def state(self):
        """Return the STATE_FIELDS as a dict, for a checkpoint."""
        state = {name: getattr(self, name) for name in STATE_FIELDS}
        state["value_counts"] = dict(self.value_counts)
        return state

    @classmethod
    def from_state(cls, column_name, position, state, values_tracked=DEFAULT_VALUES_TRACKED):
        """Return a ColumnSummary rebuilt from a state() dict."""
        summary = cls(column_name, position, values_tracked)
        for name in STATE_FIELDS:
            setattr(summary, name, state[name])
        summary.value_counts = dict(state["value_counts"])
        return summary

    def as_dict(self, values_shown=DEFAULT_VALUES_SHOWN):
        """Return the measurements as a plain dict, with values_shown common values."""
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
            "whole_number_count": self.whole_number_count,
            "true_false_count": self.true_false_count,
            "date_count": self.date_count,
            "date_time_count": self.date_time_count,
            "earliest_date": self.earliest_date,
            "latest_date": self.latest_date,
        }
        if self.number_count:
            summary["smallest_number"] = self.smallest_number
            summary["largest_number"] = self.largest_number
        return summary
