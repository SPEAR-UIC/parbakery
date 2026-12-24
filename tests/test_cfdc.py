"""parbake_v2/tests/test_cfdc.py - tests for the CFDC draft (cfdc.py)

Authors: Melanie Cornelius
"""

import json

import pytest

from cardformat import card_suffix
from cardformat.croissant import PARBAKED_CONFORMS_TO
from cards import BANNER, CFDC_DRAFT, CFDC_DRAFT_MARKDOWN_SUFFIX, FIELD_PLACEHOLDER
from cfdc import name_pattern
from scan import scan_directory


@pytest.fixture
def scanned(tmp_path):
    """Scan a directory of two matching files and one odd one; return its output directory."""
    directory = tmp_path / "power"
    directory.mkdir()
    (directory / "a.csv").write_text("node,watts\n" + "n1,10\n" * 30 + "n2,-1\n")
    (directory / "b.csv").write_text("node,watts\nn1,30\n")
    (directory / "odd.csv").write_text("node,volts\nn1,5\n")
    scan_directory(directory, tmp_path / "out", {
        "separator": ",", "preview_rows": 1000, "batch_size": None, "values_tracked": 1000,
        "values_shown": 50, "skip_identifier_check": False}, machine="POLARIS", workers=1)
    return tmp_path / "out" / "POLARIS_power"


def draft(output):
    """Return the draft card in output."""
    return json.loads((output / f"{output.name}{card_suffix(CFDC_DRAFT)}").read_text())


def test_the_draft_is_marked_and_fails_validation_on_purpose(scanned):
    card = draft(scanned)
    assert card["name"] == "POLARIS_power"
    assert card["conformsTo"] == PARBAKED_CONFORMS_TO
    assert card["description"].startswith(BANNER)


def test_the_files_are_proposed_as_a_file_set_without_the_odd_one(scanned):
    assert draft(scanned)["distribution"] == [{"@type": "cr:FileSet", "@id": "files", "name": "files",
                                               "encodingFormat": "text/csv", "includes": "*.csv"}]


@pytest.mark.parametrize("names, pattern", [
    (["ANL-ALCF-DJC-POLARIS_20220809_20221231.csv", "ANL-ALCF-DJC-POLARIS_20230101_20230630.csv"],
     "ANL-ALCF-DJC-POLARIS_*_*.csv"),
    (["jobs_a.csv", "jobs_b.csv"], "jobs_*.csv"),
    (["only.csv"], "only.csv"),
])
def test_the_name_pattern_matches_every_file(names, pattern):
    assert name_pattern(names) == pattern


def test_fields_are_the_shared_columns_in_order_undescribed_and_untyped(scanned):
    fields = draft(scanned)["recordSet"][0]["field"]
    assert [each["@id"] for each in fields] == ["records/node", "records/watts"]
    assert all(each["description"] == FIELD_PLACEHOLDER for each in fields)
    assert not any("dataType" in each or "source" in each for each in fields)


def test_judgements_are_left_empty_for_the_bakery(scanned):
    card = draft(scanned)
    # Empty, so not written.
    assert "fdc:aidrinRoles" not in card and "fdc:readinessGuidance" not in card
    assert card["fdc:card"] == {"kind": "collection", "formatVersion": 1}


def test_the_scan_evidence_and_suggestions_travel_with_the_draft(scanned):
    card = draft(scanned)
    files = {entry["name"]: entry["columns_match"] for entry in card["fdc:scan"]["files"]}
    assert files == {"a.csv": True, "b.csv": True, "odd.csv": False}
    assert card["fdc:scan"]["machine"] == "POLARIS"
    assert card["fdc:scan"]["measurements"]["watts"]["rows_seen"] == 32
    hints = {(each["suggest"], each["rule"]) for each in card["fdc:suggestions"]["watts"]}
    assert ("sentinel", "sentinel-number") in hints


def test_the_markdown_carries_the_banner_and_the_hints(scanned):
    markdown = (scanned / f"{scanned.name}{CFDC_DRAFT_MARKDOWN_SUFFIX}").read_text()
    assert BANNER in markdown
    assert "## Suggestions" in markdown
    assert "| watts | sentinel | -1 | sentinel-number |" in markdown
