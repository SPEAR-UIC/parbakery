"""parbake_v2/dfdc.py - a dataset foundation data card draft, from its CFDC and a full read

The CFDC's content is copied unchanged (REL-03). It fails validation on purpose
until the bakery finishes it.

Authors: Melanie Cornelius
"""

import copy
import mimetypes

from card_markdown import render_markdown
from cardformat import model, writer
from cards import BANNER, FIELD_PLACEHOLDER, FORMAT_VERSION, NO_TIME_SPAN
from identifiers import names_worth_checking
from mismatch import needs_review
from settings import PROGRAM_NAME, PROGRAM_VERSION
from sources import dataset_stem

VALUES_SHOWN = 10


def statistics(column):
    """Return a field's descriptive statistics from its measurements, by name (FLD-14)."""
    found = {"count": column["rows_seen"] - column["empty_count"], "empty": column["empty_count"]}
    if column.get("smallest_number") is not None:
        low, high = (int(each) if float(each).is_integer() else each
                     for each in (column["smallest_number"], column["largest_number"]))
        found.update(min=low, max=high)
    if column.get("earliest_date"):
        found.update(earliest=column["earliest_date"], latest=column["latest_date"])
    # Only exact: a list cut off at --values-tracked is the commonest of the first seen.
    if not column["distinct_count_is_at_least"]:
        found["distinct"] = column["distinct_count"]
        found["common_values"] = [{"value": each["value"], "count": each["count"]}
                                  for each in column["most_common_values"][:VALUES_SHOWN]]
    return found


def time_span(card, measured):
    """Return the dataset's time span from the card's timestamp role, or None."""
    column = measured["columns"].get(card.aidrin_roles.get("timestamp_column"))
    if not column or not column.get("earliest_date"):
        return None
    return column["earliest_date"], column["latest_date"]


def file_object(record):
    """Return the one file of the dataset (STO-06)."""
    facts = record["file"]
    media_type, compression = mimetypes.guess_type(facts["name"])
    return model.FileObject(id="file", name=facts["name"], url=facts["name"],
                            media_type=media_type or "text/csv", size=f"{facts['size_in_bytes']} B",
                            sha256=facts["sha256"], compression=compression)


def fields_of(card, measured):
    """Return the file's columns as fields: the card's own, or a placeholder for a new column."""
    present = {field.name: field for field in card.fields}
    fields = []
    for name in measured["file"]["column_names"]:
        field = present.get(name) or model.Field(id=f"records/{name}", name=name, description=FIELD_PLACEHOLDER)
        field.source_file, field.source_column = "file", name
        field.statistics = statistics(measured["columns"][name])
        fields.append(field)
    return fields


def about(record, card, measured):
    """Return the sentence that says which file this is, its rows and its time span."""
    rows = record["outcome"]["rows_read"]
    span = time_span(card, measured)
    if span is None:
        return f"This dataset is the file {record['file']['name']}: {rows:,} rows; {NO_TIME_SPAN}"
    return f"This dataset is the file {record['file']['name']}: {rows:,} rows, from {span[0]} to {span[1]}."


def build_dfdc(collection, record, measured):
    """Return the DFDC draft as a model.Card."""
    card = copy.deepcopy(collection)
    # The bakery writes these for the collection; a dataset card has its own or none.
    card.version = card.date_created = card.date_published = card.date_modified = None
    card.citation = card.url = card.identifier = card.card_id = card.sign_off = None
    card.change_log, card.validation, card.file_sets = [], [], []
    # STO-05 is the collection's: one dataset file is written once, never still receiving data.
    card.is_live = None
    span = time_span(collection, measured)
    card.temporal_coverage = f"{span[0]}/{span[1]}" if span else None

    card.kind, card.format_version, card.draft_format = "dataset", FORMAT_VERSION, True
    card.name = dataset_stem(record["file"]["name"])
    card.description = f"{BANNER}\n\n{collection.description or ''}\n\n{about(record, collection, measured)}"
    card.part_of = record["card"]["url"] or record["card"]["id"]
    card.files = [file_object(record)]
    card.record_sets[0].fields = fields_of(card, measured)
    card.collection = model.CollectionRef(**{key: record["card"][key] for key in
                                             ("id", "version", "url", "file_name", "sha256")})
    card.collection_sign_off = collection.sign_off
    card.generated_by = [model.Program(name=PROGRAM_NAME, version=PROGRAM_VERSION)]
    card.identifier_check = model.IdentifierCheck(
        tool=record["measured_by"], date=record["finished_at"], file_sha256=record["file"]["sha256"],
        ran=measured["identifiers"]["checked"],
        columns_of_concern=names_worth_checking(measured["identifiers"]["columns_of_concern"]))
    card.mismatch = record["mismatch"]
    card.readiness = record.get("readiness", [])
    card.draft = model.Draft(status=BANNER, needs_review=needs_review(record["mismatch"]))
    return card


def dfdc_files(collection, record, measured):
    """Return (card text, Markdown text) of the DFDC draft."""
    plugin = writer()
    text = plugin.write(build_dfdc(collection, record, measured))
    return text, render_markdown(plugin.read(text))
