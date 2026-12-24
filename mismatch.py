"""parbake_v2/mismatch.py - how a dataset differs from its collection card (REL-02, REL-03, REL-06)

A meaning flag is raised only when the measurements make it certain; a check the
measurements cannot settle is listed as not checked, never passed.

Authors: Melanie Cornelius
"""

from cardformat import model
from collection import is_complete

# Type: the count that must equal the filled rows. Boolean is not checked: cards
# rightly type 0/1 columns as boolean.
TYPE_COUNTS = {"integer": "whole_number_count", "float": "number_count",
               "date": "date_count", "datetime": "date_time_count"}
CODES_SHOWN = 20


def table_codes(card, field):
    """Return the codes of the decoding table field references, or None if it has none."""
    for target in field.references:
        table_id = target.rsplit("/", 1)[0]
        for table in card.tables:
            if table.id == table_id:
                return set(table.codes)
    return None


def meaning_flags(card_field, column, codes):
    """Return (flags, unchecked) for one field present in both card and file."""
    flags, unchecked = [], []
    name = card_field.name
    filled = column["rows_seen"] - column["empty_count"]
    key = TYPE_COUNTS.get(card_field.type)
    if key and filled and column[key] != filled:
        flags.append(model.MeaningFlag(field=name, check="data_type",
                                       detail=f"{filled - column[key]:,} of {filled:,} values are not "
                                              f"{card_field.type}"))
    if codes is not None:
        if not is_complete(column):
            unchecked.append({"field": name, "check": "decoding-table",
                              "reason": "too many distinct values to list them all"})
        else:
            unknown = sorted({each["value"] for each in column["most_common_values"]} - codes)
            if unknown:
                shown = ", ".join(unknown[:CODES_SHOWN]) + (" ..." if len(unknown) > CODES_SHOWN else "")
                flags.append(model.MeaningFlag(field=name, check="decoding-table",
                                               detail=f"{len(unknown)} code(s) not in the table: {shown}"))
    return flags, unchecked


def mismatch(card, measured):
    """Return how a file's measurements differ from its collection card, as a model.Mismatch."""
    fields = {field.name: field for field in card.fields}
    columns = measured["file"]["column_names"]
    flags, unchecked = [], []
    for name in columns:
        if name in fields:
            found, skipped = meaning_flags(fields[name], measured["columns"][name],
                                           table_codes(card, fields[name]))
            flags += found
            unchecked += skipped
    return model.Mismatch(unmatched_columns=[name for name in columns if name not in fields],
                          missing_fields=[name for name in fields if name not in columns],
                          meaning_flags=flags, not_checked=unchecked)


def needs_review(block):
    """Return whether a mismatch sends the dataset card to a person (REL-02, REL-03, REL-06)."""
    return bool(block.unmatched_columns or block.missing_fields or block.meaning_flags)
