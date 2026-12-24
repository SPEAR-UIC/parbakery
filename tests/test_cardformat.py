"""parbake_v2/tests/test_cardformat.py - tests for the Croissant plugin's reader and writer on parbake's drafts

Authors: Melanie Cornelius
"""

import json

import pytest
import rdflib

import settings
from cardformat import UnknownFormat, card_suffix, croissant, model, plugin_for, plugin_named, writer
from cards import CFDC_DRAFT
from scan import scan_directory


def content(text):
    """Return a card's JSON with empty values dropped, for comparing content."""
    def keep(node):
        """Return node without its empty values, at any depth."""
        if isinstance(node, dict):
            kept = {key: keep(value) for key, value in node.items()}
            return {key: value for key, value in kept.items() if value not in (None, "", [], {})}
        if isinstance(node, list):
            return [keep(each) for each in node]
        return node
    return keep(json.loads(text))


@pytest.fixture
def draft(tmp_path):
    """Return the text of a collection draft from a small scan."""
    directory = tmp_path / "power"
    directory.mkdir()
    (directory / "a.csv").write_text("node,watts,when\nn1,10,2024-01-01T00:00:00\nn2,-1,2024-01-02T00:00:00\n")
    scan_directory(directory, tmp_path / "out", {
        "separator": ",", "preview_rows": 1000, "batch_size": None, "values_tracked": 1000,
        "values_shown": 50, "skip_identifier_check": False}, machine="POLARIS", workers=1)
    return (tmp_path / "out" / "POLARIS_power" / f"POLARIS_power{card_suffix(CFDC_DRAFT)}").read_text()


def test_a_collection_draft_survives_a_round_trip(draft):
    card = croissant.read(draft)
    assert card.unread == [] and card.draft_format and card.draft.outstanding
    assert card.scan["schema_fingerprint"] and "watts" in card.suggestions
    assert content(croissant.write(card)) == content(draft)


def test_working_data_is_written_as_given(draft):
    card = croissant.read(draft)
    written = json.loads(croissant.write(card))
    assert written["fdc:scan"] == json.loads(draft)["fdc:scan"]
    assert written["fdc:suggestions"] == json.loads(draft)["fdc:suggestions"]


def test_a_card_built_from_the_model_is_written_in_croissant():
    card = model.Card(kind="dataset", name="jobs", criteria_version="1.0", card_id="POLARIS/DJC/jobs",
                      creators=[model.Agent(name="ALCF", kind="organization")],
                      files=[model.FileObject(id="file", name="jobs.csv", sha256="0" * 64)],
                      record_sets=[model.RecordSet(id="records", fields=[
                          model.Field(id="records/EXIT", name="EXIT", type="integer", source_file="file",
                                      source_column="EXIT", statistics={"count": 2, "min": 0})])])
    written = json.loads(croissant.write(card))
    assert written["conformsTo"][0] == "http://mlcommons.org/croissant/1.1"
    assert written["creator"] == [{"@type": "sc:Organization", "name": "ALCF"}]
    field = written["recordSet"][0]["field"][0]
    assert field["dataType"] == "sc:Integer"
    assert field["source"] == {"fileObject": {"@id": "file"}, "extract": {"column": "EXIT"}}
    assert field["annotation"][1] == {"@type": "cr:Field", "@id": "records/EXIT/min", "name": "min", "value": 0,
                                      "equivalentProperty": "sc:minValue"}
    assert croissant.read(croissant.write(card)).fields[0].statistics == {"count": 2, "min": 0}


@pytest.mark.parametrize("written, name, kind", [
    ("Argonne National Laboratory", "Argonne National Laboratory", None),
    ({"@type": "sc:Organization", "name": "ALCF"}, "ALCF", "organization"),
])
def test_the_source_organization_survives_a_round_trip(written, name, kind):
    document = json.dumps({"@context": croissant.CONTEXT, "sourceOrganization": written})
    card = croissant.read(document)
    assert card.source_organization == model.Agent(name=name, kind=kind)
    assert json.loads(croissant.write(card))["sourceOrganization"] == written
    # The schema.org vocabulary defines it, so CORE-01 does not flag it.
    assert card.undefined_terms == []


@pytest.mark.parametrize("is_live", [True, False])
def test_the_access_method_and_whether_the_collection_is_live_survive_a_round_trip(is_live):
    card = model.Card(access_method="HTTPS download from https://example.org/data", is_live=is_live,
                      audience="internal")
    written = json.loads(croissant.write(card))
    assert written["fdc:accessMethod"] == card.access_method
    assert written["isLiveDataset"] is is_live
    assert written["fdc:audience"] == "internal"
    read = croissant.read(json.dumps(written))
    assert (read.access_method, read.is_live, read.audience) == (card.access_method, is_live, "internal")
    assert read.undefined_terms == []


def test_the_federal_publication_keys_survive_a_round_trip():
    card = model.Card(contract_number="AC02-06CH11357", program_office="DOE Office of Science",
                      osti_product_type="DA", report_number="ANL/ALCF-24/1",
                      contact="support@alcf.anl.gov", access_procedure="Request an ALCF account.")
    written = json.loads(croissant.write(card))
    assert written["funding"] == {"@type": "sc:Grant", "identifier": "AC02-06CH11357",
                                  "funder": {"name": "DOE Office of Science"}}
    read = croissant.read(json.dumps(written))
    keys = ("contract_number", "program_office", "osti_product_type", "report_number",
            "contact", "access_procedure")
    assert [getattr(read, key) for key in keys] == [getattr(card, key) for key in keys]
    assert read.unread == [] and read.undefined_terms == []


def test_records_read_survives_a_round_trip_in_the_validation_block():
    card = model.Card(validation=[model.ValidatorRun(name="bakery_v2 FDC validator", records_read=True)])
    written = json.loads(croissant.write(card))
    assert written["fdc:validation"][0]["recordsRead"] is True
    assert croissant.read(json.dumps(written)).validation[0].records_read is True


def test_the_time_span_survives_a_round_trip_as_an_iso_interval():
    card = model.Card(temporal_coverage="2022-08-09/2022-12-31")
    written = json.loads(croissant.write(card))
    assert written["temporalCoverage"] == card.temporal_coverage
    read = croissant.read(json.dumps(written))
    assert read.temporal_coverage == card.temporal_coverage
    assert read.undefined_terms == []


def test_code_documentation_survives_a_round_trip():
    card = model.Card(record_sets=[model.RecordSet(id="records", fields=[
        model.Field(id="records/EXIT", name="EXIT", code_documentation="https://example.org/pbs/exit-codes")])])
    written = json.loads(croissant.write(card))
    assert written["recordSet"][0]["field"][0]["fdc:codeDocumentation"] == "https://example.org/pbs/exit-codes"
    read = croissant.read(json.dumps(written))
    assert read.fields[0].code_documentation == "https://example.org/pbs/exit-codes"
    assert read.unread == [] and read.undefined_terms == []


def test_a_missing_id_is_left_out_never_written_as_none():
    card = model.Card(record_sets=[model.RecordSet(fields=[model.Field(name="EXIT", statistics={"count": 1})])],
                      tables=[model.DecodingTable(name="exits", codes={"0": "ok"})])
    assert "None" not in croissant.write(card)


def test_cards_are_written_with_the_plugin_the_setting_names(monkeypatch):
    assert writer() is croissant and card_suffix(".cfdc") == ".cfdc.json"
    monkeypatch.setattr(settings, "CARD_FORMAT", "xml")
    with pytest.raises(UnknownFormat, match="no card format plugin named xml"):
        writer()


def test_a_card_no_plugin_claims_is_refused():
    assert plugin_named("croissant") is croissant
    assert plugin_for(croissant.write(model.Card(name="x"))) is croissant
    with pytest.raises(UnknownFormat):
        plugin_for("<card/>")


def test_an_aidrin_value_is_one_json_literal_never_expanded_as_terms():
    card = model.Card(kind="dataset", name="jobs", readiness=[model.Metric(
        name="correlations", status="computed", value={"Correlation scores": {"A vs B": 1.0}})])
    graph = rdflib.Graph().parse(data=croissant.write(card), format="json-ld")
    assert not any("Correlation" in str(predicate) for predicate in graph.predicates())
    assert croissant.read(croissant.write(card)).readiness[0].value == card.readiness[0].value
