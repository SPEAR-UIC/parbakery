"""parbake_v2/tests/test_dfdc.py - tests for the DFDC draft (dfdc.py through dataset.py)

Authors: Melanie Cornelius
"""

import hashlib
import json

import pytest

from cardformat import card_suffix
from cardformat.croissant import CONTEXT, CROISSANT_1_1, PARBAKED_CONFORMS_TO
from cards import DFDC_DRAFT, DFDC_DRAFT_MARKDOWN_SUFFIX, FDC_CRITERIA, FIELD_PLACEHOLDER
from dataset import measure_dataset

CARD = {
    "@context": CONTEXT, "conformsTo": [CROISSANT_1_1, FDC_CRITERIA], "name": "POLARIS DJC", "version": "1.2.0",
    "description": "Jobs on Polaris.", "url": "https://example.org/polaris-djc",
    "license": "https://example.org/licence", "citeAs": "@misc{x}", "fdc:changeLog": [],
    "fdc:card": {"kind": "collection", "formatVersion": 1, "id": "POLARIS/DJC"},
    "fdc:signOff": {"name": "Melanie Cornelius", "date": "2026-11-10"},
    "fdc:aidrinRoles": {"timestamp_column": "WHEN"},
    "recordSet": [
        {"@id": "records", "field": [
            {"@id": "records/WHEN", "name": "WHEN", "dataType": "sc:DateTime", "description": "End."},
            {"@id": "records/WATTS", "name": "WATTS", "dataType": "sc:Integer",
             "description": "Power.", "fdc:unit": "W"},
            {"@id": "records/EXIT", "name": "EXIT", "dataType": "sc:Integer", "description": "Exit.",
             "references": {"field": {"@id": "exits/code"}}},
            {"@id": "records/RACK", "name": "RACK", "dataType": "sc:Text", "description": "Rack."}]},
        {"@id": "exits", "dataType": "sc:Enumeration",
         "data": [{"exits/code": "0", "exits/meaning": "ok"}, {"exits/code": "1", "exits/meaning": "bad"}]}],
}


@pytest.fixture
def draft(tmp_path):
    """Read a small file against CARD; return (draft, card path, data path, output)."""
    card_path = tmp_path / "POLARIS_DJC.cfdc.json"
    card_path.write_text(json.dumps(CARD))
    data = tmp_path / "jobs_2024.csv"
    data.write_text("WHEN,WATTS,EXIT,GPU\n2024-01-02 03:00:00,100,0,a\n"
                    "2024-03-04 05:00:00,300,1,b\n2024-02-01 00:00:00,200,137,c\n")
    measure_dataset(data, card_path, tmp_path / "out", aidrin=None)
    output = tmp_path / "out" / "jobs_2024"
    return json.loads((output / f"jobs_2024{card_suffix(DFDC_DRAFT)}").read_text()), card_path, data, output


def fields_of(card):
    """Return the main record set's fields by name."""
    return {field["name"]: field for field in card["recordSet"][0]["field"]}


def test_the_draft_names_its_collection_and_file(draft):
    card, card_path, data, output = draft
    assert card["conformsTo"] == PARBAKED_CONFORMS_TO
    assert card["name"] == "jobs_2024"
    assert card["isPartOf"] == {"@id": "https://example.org/polaris-djc"}
    assert card["fdc:collectionCard"]["version"] == "1.2.0"
    assert card["fdc:collectionCard"]["sha256"] == hashlib.sha256(card_path.read_bytes()).hexdigest()
    assert card["distribution"][0]["sha256"] == hashlib.sha256(data.read_bytes()).hexdigest()
    assert card["distribution"][0]["encodingFormat"] == "text/csv"
    assert (output / f"jobs_2024{DFDC_DRAFT_MARKDOWN_SUFFIX}").exists()


def test_the_collections_content_is_copied_and_its_own_keys_are_not(draft):
    card = draft[0]
    assert card["license"] == CARD["license"]
    assert fields_of(card)["WATTS"]["fdc:unit"] == "W"
    assert card["recordSet"][1]["data"] == CARD["recordSet"][1]["data"]
    assert card["fdc:collectionSignOff"] == CARD["fdc:signOff"]
    for key in ("version", "citeAs", "url", "fdc:changeLog", "fdc:signOff"):
        assert key not in card
    assert card["fdc:card"]["kind"] == "dataset"


def test_every_file_column_maps_to_one_field_with_statistics(draft):
    fields = fields_of(draft[0])
    assert list(fields) == ["WHEN", "WATTS", "EXIT", "GPU"]
    assert fields["GPU"]["description"] == FIELD_PLACEHOLDER
    assert all(field["source"]["extract"]["column"] == name for name, field in fields.items())
    stats = {each["name"]: each["value"] for each in fields["WATTS"]["annotation"]}
    assert (stats["count"], stats["min"], stats["max"], stats["distinct"]) == (3, 100, 300, 3)
    assert isinstance(stats["min"], int)
    when = {each["name"]: each["value"] for each in fields["WHEN"]["annotation"]}
    assert when["earliest"] == "2024-01-02T03:00:00+00:00"


def test_the_time_span_comes_from_the_timestamp_role(draft):
    assert draft[0]["description"].endswith(
        "3 rows, from 2024-01-02T03:00:00+00:00 to 2024-03-04T05:00:00+00:00.")
    assert draft[0]["temporalCoverage"] == \
        "2024-01-02T03:00:00+00:00/2024-03-04T05:00:00+00:00"


def test_mismatch_is_recorded_and_sends_the_draft_to_review(draft):
    card = draft[0]
    assert card["fdc:mismatch"]["unmatchedColumns"] == ["GPU"]
    assert card["fdc:mismatch"]["missingFields"] == ["RACK"]
    assert card["fdc:mismatch"]["meaningFlags"][0]["detail"] == "1 code(s) not in the table: 137"
    assert card["fdc:draft"]["needsReview"]
    assert card["fdc:identifierCheck"]["ran"]
