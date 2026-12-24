"""parbake_v2/tests/test_mismatch.py - tests for mismatches against the collection card (mismatch.py)

Authors: Melanie Cornelius
"""

import pandas

from cardformat import model
from mismatch import mismatch, needs_review
from measuring import ColumnSummary


def measured(**columns):
    """Return one file's measurements for columns given as value lists."""
    result = {}
    for name, values in columns.items():
        summary = ColumnSummary(name, 0)
        summary.add_batch(pandas.Series([str(value) for value in values], dtype=str))
        result[name] = summary.as_dict(256)
    return {"file": {"column_names": list(columns)}, "columns": result}


def card(*fields, codes=("0", "1")):
    """Return a card with fields (name, type) and an exit-code table linked from EXIT."""
    entries = [model.Field(name=name, type=kind, references=["exits/code"] if name == "EXIT" else [])
               for name, kind in fields]
    return model.Card(record_sets=[model.RecordSet(id="records", fields=entries)],
                      tables=[model.DecodingTable(id="exits", codes={code: "m" for code in codes})])


def test_a_matching_file_has_no_mismatch():
    block = mismatch(card(("EXIT", "integer"), ("NODE", "text")),
                  measured(EXIT=["0", "1", "1"], NODE=["a", "b", "c"]))
    assert not needs_review(block)
    assert block == model.Mismatch()


def test_new_and_missing_columns_are_mismatches_both_ways():
    block = mismatch(card(("EXIT", "integer"), ("NODE", "text")),
                  measured(EXIT=["0"], GPU=["1"]))
    assert block.unmatched_columns == ["GPU"]
    assert block.missing_fields == ["NODE"]
    assert needs_review(block)


def test_codes_missing_from_the_table_are_flagged():
    block = mismatch(card(("EXIT", "integer")), measured(EXIT=["0", "1", "137", "-29"]))
    assert block.meaning_flags == [model.MeaningFlag(field="EXIT", check="decoding-table",
                                                     detail="2 code(s) not in the table: -29, 137")]


def test_too_many_codes_to_list_is_not_checked_rather_than_passed():
    block = mismatch(card(("EXIT", "integer")), measured(EXIT=[str(code) for code in range(300)]))
    assert block.meaning_flags == []
    assert block.not_checked[0]["check"] == "decoding-table"


def test_a_type_the_values_contradict_is_flagged():
    block = mismatch(card(("WATTS", "integer"), ("WHEN", "datetime"), ("FLAG", "boolean")),
                  measured(WATTS=["1", "2.5", ""], WHEN=["2024-05-02 10:00:00", "soon"],
                           FLAG=["0", "1"]))
    assert [(flag.field, flag.detail) for flag in block.meaning_flags] == [
        ("WATTS", "1 of 2 values are not integer"),
        ("WHEN", "1 of 2 values are not datetime")]
