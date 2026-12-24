"""parbake_v2/collection.py - a collection's columns and combined measurements

Authors: Melanie Cornelius
"""

import hashlib
import json
from collections import Counter
from itertools import chain, zip_longest
from pathlib import Path

from measuring import is_all_empty

FINGERPRINT_LENGTH = 12
SUMMED_KEYS = ("rows_seen", "empty_count", "null_like_text_count", "number_count",
               "not_a_number_count", "whole_number_count", "true_false_count",
               "date_count", "date_time_count")
LOWEST_KEYS = ("shortest_value_length", "smallest_number", "earliest_date")
HIGHEST_KEYS = ("longest_value_length", "largest_number", "latest_date")
EXAMPLES = 8


def schema_fingerprint(column_names):
    """Return the first 12 hex digits of sha256 over the length-prefixed names."""
    # Length-prefixed, so no name can pass for two.
    joined = "".join(f"{len(name)}:{name}" for name in column_names)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:FINGERPRINT_LENGTH]


def read_members(output, manifest):
    """Return (name, measurements) for each file the scan measured, in scan order."""
    return [(entry["name"], json.loads((Path(output) / entry["measured"]).read_text(encoding="utf-8")))
            for entry in manifest["files"] if entry["ok"]]


def reference_columns(members):
    """Return (columns, file count) for the column list most files share."""
    # most_common keeps insertion order among ties, and members are in file order.
    votes = Counter(tuple(measured["file"]["column_names"]) for _, measured in members)
    return votes.most_common(1)[0] if votes else ((), 0)


def difference_from(reference, columns):
    """Return how columns differ from reference, or None if they do not."""
    if tuple(columns) == tuple(reference):
        return None
    missing = [name for name in reference if name not in columns]
    extra = [name for name in columns if name not in reference]
    return {"missing": missing, "extra": extra, "reordered": not missing and not extra}


def is_complete(column):
    """Return whether a file's value list holds every distinct value it saw."""
    return (not column["distinct_count_is_at_least"]
            and column["distinct_count"] == len(column["most_common_values"]))


def single_value(columns):
    """Return (True, value) if every file holds the same one value, else (False, None)."""
    tops = {column["most_common_values"][0]["value"] for column in columns
            if column["holds_one_value"] and column["most_common_values"]}
    if len(tops) == 1 and all(column["holds_one_value"] for column in columns):
        return True, tops.pop()
    return False, None


def examples(columns):
    """Return up to EXAMPLES {value, count, exact}, commonest first; ties from each file in turn."""
    tracked = [{entry["value"]: entry["count"] for entry in column["most_common_values"]}
               for column in columns]
    lists = (column["most_common_values"] for column in columns)
    order = dict.fromkeys(entry["value"] for entry in
                          chain.from_iterable(zip_longest(*lists)) if entry)
    chosen = sorted(order, key=lambda value: -sum(counts.get(value, 0) for counts in tracked))
    # A tracked value is counted from its first row: inexact only where a file was too full to track it.
    return [{"value": value, "count": sum(counts.get(value, 0) for counts in tracked),
             "exact": all(value in counts or is_complete(column)
                          for counts, column in zip(tracked, columns))}
            for value in chosen[:EXAMPLES]]


def combine_column(columns):
    """Return one column's as_dict() measurements combined over files."""
    combined = {"files_seen": len(columns)}
    for key in SUMMED_KEYS:
        combined[key] = sum(column[key] for column in columns)
    for key in LOWEST_KEYS + HIGHEST_KEYS:
        present = [column[key] for column in columns if column.get(key) is not None]
        if present:
            combined[key] = min(present) if key in LOWEST_KEYS else max(present)
    combined["is_all_empty"] = is_all_empty(combined["rows_seen"], combined["empty_count"])
    combined["is_all_numbers"] = (combined["rows_seen"] > combined["empty_count"]
                                  and combined["not_a_number_count"] == 0)

    totals = Counter()
    for column in columns:
        totals.update({entry["value"]: entry["count"] for entry in column["most_common_values"]})
    if all(is_complete(column) for column in columns):
        combined["distinct_count"] = len(totals)
        combined["distinct_count_is_at_least"] = False
        combined["values"] = [{"value": value, "count": count} for value, count in
                              sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))]
    else:
        combined["distinct_count"] = max([len(totals)] + [column["distinct_count"]
                                                          for column in columns])
        combined["distinct_count_is_at_least"] = True
        combined["examples"] = examples(columns)
    combined["holds_one_value"], combined["single_value"] = single_value(columns)
    return combined


def combine_identifiers(members):
    """Return, per flagged column, its matched words and the files behind each verdict."""
    flagged = {}
    for name, measured in members:
        for entry in measured["identifiers"]["columns_of_concern"]:
            column = flagged.setdefault(entry["column_name"],
                                        {"matched_words": entry["matched_words"], "verdicts": {}})
            column["verdicts"].setdefault(entry["verdict"], []).append(name)
    return flagged


def summarize_collection(output, manifest):
    """Return the collection's columns, differing files and combined measurements."""
    members = read_members(output, manifest)
    columns, _ = reference_columns(members)
    matching, differing = [], []
    for name, measured in members:
        difference = difference_from(columns, measured["file"]["column_names"])
        if difference is None:
            matching.append((name, measured))
        else:
            differing.append({"name": name, **difference})
    measurements = {}
    if matching:
        measurements = {column: combine_column([measured["columns"][column]
                                                for _, measured in matching])
                        for column in columns}
    return {
        "columns": list(columns),
        "schema_fingerprint": schema_fingerprint(columns),
        "files_measured": len(members),
        "files_matching": len(matching),
        "files_differing": differing,
        "identifier_check_ran": bool(members) and all(measured["identifiers"]["checked"]
                                                      for _, measured in members),
        "measurements": measurements,
        "identifiers": combine_identifiers(matching),
    }
