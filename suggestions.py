"""parbake_v2/suggestions.py - hints for the expert from a collection's measurements

Each hint names its rule and reason. parbake never applies one; a person does.

Authors: Melanie Cornelius
"""

import pandas
from pandas.tseries.api import guess_datetime_format

from identifiers import name_parts, watched_words
from settings import (
    ANONYMISED_NAME_PART,
    CODED_MAX_VALUES,
    SINGLE_VALUE_THRESHOLD,
    CODED_NAME_PARTS,
    ENUMERATION_MAX_VALUES,
    ENUMERATION_ROWS_PER_VALUE,
    SENTINEL_NUMBERS,
)

# First match wins: whole numbers are numbers too.
TYPE_RULES = (
    ("all-true-false", "true_false_count", "boolean"),
    ("all-whole-numbers", "whole_number_count", "integer"),
    ("all-numbers", "number_count", "float"),
    ("all-dates", "date_count", "date"),
    ("all-date-times", "date_time_count", "datetime"),
)


def hint(kind, value, rule, reason):
    """Return one suggestion."""
    return {"suggest": kind, "value": value, "rule": rule, "reason": reason}


def data_type(column):
    """Return the data type hint; None for an empty column."""
    filled = column["rows_seen"] - column["empty_count"]
    if not filled:
        return None
    for rule, key, suggested in TYPE_RULES:
        if column[key] == filled:
            return hint("data_type", suggested, rule, f"{filled:,} of {filled:,} values")
    return hint("data_type", "text", "mixed-or-text", "no one type covers every value")


def roles(name, flagged):
    """Return role and anonymity hints from the column name and the identifier check."""
    parts = name_parts(name)
    found = watched_words(name)
    hints = []
    if found:
        hints.append(hint("role", "quasi_identifiers", "sensitive-name",
                          f"name contains {', '.join(found)}"))
    if ANONYMISED_NAME_PART in parts:
        hints.append(hint("anonymization", "anonymised stand-in", "genid-name",
                          f"name contains {ANONYMISED_NAME_PART.upper()}"))
    for verdict, files in sorted((flagged or {}).get("verdicts", {}).items()):
        hints.append(hint("anonymization", verdict, "identifier-check", f"in {len(files)} file(s)"))
    return hints


def enumeration(name, column):
    """Return a decoding-table hint when few known values cover the column."""
    values = column.get("values")
    filled = column["rows_seen"] - column["empty_count"]
    coded = CODED_NAME_PARTS.intersection(name_parts(name))
    limit = CODED_MAX_VALUES if coded else ENUMERATION_MAX_VALUES
    # One value is a constant; quiet() flags it.
    if not values or not 2 <= len(values) <= limit:
        return None
    if filled < ENUMERATION_ROWS_PER_VALUE * len(values):
        return None
    rule, reason = "few-distinct", f"{len(values)} distinct values in {filled:,} rows"
    if coded:
        rule, reason = "coded-name", f"{reason}; name contains {', '.join(sorted(coded))}"
    return hint("enumeration", [entry["value"] for entry in values], rule, reason)


def sentinels(column):
    """Return hints for a no-value number at an extreme, and for null-like text."""
    hints = []
    # A constant column has one extreme, not two.
    for number in sorted({column.get("smallest_number"), column.get("largest_number")}
                         & SENTINEL_NUMBERS):
        hints.append(hint("sentinel", str(int(number)), "sentinel-number",
                          f"{int(number)} is the column's smallest or largest number"))
    if column["null_like_text_count"]:
        hints.append(hint("sentinel", "null-like text", "null-like-text",
                          f"{column['null_like_text_count']:,} values such as NA or null"))
    return hints


def samples(column):
    """Return the column's listed values: all of them, or its examples."""
    listed = column.get("values") or column.get("examples") or []
    return [each["value"] for each in listed]


def parses(values, form):
    """Return whether every value parses with the strftime format form."""
    return bool(pandas.to_datetime(pandas.Series(values), format=form, errors="coerce").notna().all())


def time_format(column):
    """Return a hint for the format every sampled value of a date or time column has."""
    filled = column["rows_seen"] - column["empty_count"]
    values = samples(column)
    if not filled or filled not in (column["date_count"], column["date_time_count"]) or not values:
        return None
    formats = {guess_datetime_format(value) for value in values}
    if None in formats:
        return None
    if len(formats) > 1:
        return hint("flag", "mixed formats", "mixed-time-formats",
                    f"sampled values use {' and '.join(sorted(formats))}")
    found = formats.pop()
    reason = f"all {len(values)} sampled values match"
    # Year-first dates are year-month-day; only others can swap day and month.
    swapped = None if found.startswith("%Y") else guess_datetime_format(values[0], dayfirst=True)
    if swapped and swapped != found and parses(values, swapped):
        reason += f"; {swapped} fits too: check day and month order"
    return hint("time_format", found, "guessed-format", reason)


def quiet(column):
    """Return a hint flagging an empty or constant column."""
    if column["is_all_empty"]:
        return hint("flag", "empty", "all-empty", "empty in every row read")
    if column["holds_one_value"]:
        return hint("flag", "constant", "one-value",
                    f"{column['single_value']!r} in {SINGLE_VALUE_THRESHOLD:.0%} or more of rows in every file")
    return None


def suggest(summary):
    """Return {column: [hints]} for a summarize_collection() result."""
    suggestions = {}
    for name in summary["columns"]:
        column = summary["measurements"].get(name)
        if column is None:
            continue
        hints = [data_type(column), time_format(column), enumeration(name, column), quiet(column)]
        hints += roles(name, summary["identifiers"].get(name)) + sentinels(column)
        hints = [each for each in hints if each is not None]
        if hints:
            suggestions[name] = hints
    return suggestions
