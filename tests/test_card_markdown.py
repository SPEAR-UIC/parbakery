"""parbake_v2/tests/test_card_markdown.py - tests for rendering a card as Markdown (card_markdown.py)

Authors: Melanie Cornelius
"""

import pytest

from card_markdown import main, render_markdown
from cardformat import croissant, model


@pytest.fixture
def card():
    """Return a small finished collection card with one decoding table."""
    return model.Card(
        kind="collection", name="POLARIS_djc", description="Jobs on Polaris.", version="1.0.0",
        format="Croissant", format_release="1.1", criteria_version="1.0",
        creators=[model.Agent(name="ALCF", kind="organization")], keywords=["jobs", "PBS"],
        file_sets=[model.FileSet(id="files", name="files", media_type="text/csv", pattern="jobs_*.csv")],
        record_sets=[model.RecordSet(id="records", name="records", fields=[
            model.Field(name="EXIT_STATUS", type="integer", description="Exit status.")])],
        tables=[model.DecodingTable(id="exit_status", name="exit_status", codes={"0": "success", "-29": "killed"})],
        limitations=["None known."])


def test_a_card_renders_every_section(card):
    text = render_markdown(card)
    assert text.startswith("# POLARIS_djc\n\nJobs on Polaris.\n")
    assert "- **Publisher:** ALCF" in text and "- **Keywords:** jobs, PBS" in text
    assert "- **Conforms to:** Croissant 1.1, FDC criteria 1.0" in text
    assert "- **files**\n    - Format: text/csv" in text
    assert "| `EXIT_STATUS` | Integer | Exit status. |" in text
    assert "## Value decodings" in text and "| -29 | killed |" in text
    assert "### Known limitations & data-quality notes\n\n- None known." in text
    assert text.endswith("do not edit this document by hand.*\n")


def test_the_federal_publication_keys_are_rendered(card):
    card.contract_number, card.contact = "AC02-06CH11357", "support@alcf.anl.gov"
    text = render_markdown(card)
    assert "- **DOE contract:** AC02-06CH11357" in text
    assert "- **Contact:** support@alcf.anl.gov" in text


def test_a_decoding_table_is_not_a_record_set_of_fields(card):
    text = render_markdown(card)
    assert "### `records`" not in text and "| `code` |" not in text


def test_a_draft_says_so(card):
    card.draft_format = True
    assert "- **Conforms to:** nothing yet: this is a draft" in render_markdown(card)


def test_the_command_line_renders_a_card_file(tmp_path, card, capsys):
    path = tmp_path / "card.json"
    path.write_text(croissant.write(card))
    main([str(path), str(tmp_path / "card.md")])
    assert (tmp_path / "card.md").read_text() == render_markdown(croissant.read(path.read_text()))
    main([str(path)])
    assert capsys.readouterr().out.startswith("# POLARIS_djc")


def test_a_file_that_is_not_a_card_is_refused(tmp_path):
    path = tmp_path / "junk.json"
    path.write_text("[1, 2]")
    with pytest.raises(SystemExit, match="no card format plugin"):
        main([str(path)])


@pytest.fixture
def dataset(card):
    """Return the card as a dataset card with stage 3 and 4 results."""
    card.kind = "dataset"
    card.aidrin_roles = {"id_column": "USERNAME_GENID"}
    card.readiness = [
        model.Metric(name="duplicity", status="computed", value={"duplicity": 0.0}, headline=0.0,
                     threshold_result="within"),
        model.Metric(name="correlations", status="computed",
                     value={f"column_{n}": {"other": 0.5} for n in range(20)}, threshold_result="not set"),
        model.Metric(name="k-anonymity", status="not applicable", reason="needs role(s): quasi_identifiers")]
    card.identifier_check = model.IdentifierCheck(ran=True, tool="describe_csv",
                                                  columns_of_concern=["USERNAME_GENID"])
    card.mismatch = model.Mismatch(unmatched_columns=["NEW"], meaning_flags=[
        model.MeaningFlag(field="EXIT_STATUS", check="decoding-table", detail="1 code(s) not in the table: 7")],
        resolved={"NEW": "Added in 2023."})
    card.sign_off = model.SignOff(reference="POLARIS/DJC/first")
    card.collection_sign_off = model.SignOff(name="A. Expert", date="2026-12-01")
    return card


def test_a_dataset_card_renders_its_results(dataset):
    text = render_markdown(dataset)
    assert "| duplicity | computed | 0 | within |" in text
    assert "| k-anonymity | not applicable | needs role(s): quasi_identifiers |  |" in text
    assert "- **Columns of concern:** USERNAME_GENID" in text
    assert "- **Columns not on the collection card:** `NEW`" in text
    assert "| `EXIT_STATUS` | decoding-table | 1 code(s) not in the table: 7 |" in text
    assert "| NEW | Added in 2023. |" in text
    assert "- **Signed off:** relies on signed card POLARIS/DJC/first (VAL-07)" in text
    assert "- **Collection card signed off:** A. Expert on 2026-12-01" in text
    assert "## AIDRIN roles" not in text


def test_a_structured_metric_value_is_left_to_the_card_file(dataset):
    text = render_markdown(dataset)
    assert "| correlations | computed | structured: see the card file | not set |" in text
    assert "column_0" not in text


def test_the_change_log_is_rendered(card):
    card.change_log = [model.Change(version="1.0.0", summary="First release.", date="2026-12-01"),
                       model.Change(version="1.1.0", revision="b", summary="Fixed EXIT_STATUS.")]
    text = render_markdown(card)
    assert "## Change log" in text
    assert "| 1.0.0 |  | 2026-12-01 | First release. |" in text
    assert "| 1.1.0 | b |  | Fixed EXIT_STATUS. |" in text


def test_a_collection_card_renders_roles_and_guidance(card):
    card.aidrin_roles = {"quasi_identifiers": ["USERNAME_GENID", "QUEUE"]}
    card.guidance = [model.Guidance(metric="duplicity", meaning="Share of repeated rows.",
                                    comparison="<=", threshold=0.01)]
    text = render_markdown(card)
    assert "- **quasi_identifiers:** USERNAME_GENID, QUEUE" in text
    assert "| duplicity | Share of repeated rows. | <= 0.01 |" in text


def test_empty_results_are_skipped(card):
    text = render_markdown(card)
    for heading in ("Readiness", "AIDRIN roles", "Identifier check", "Mismatches", "Sign-off",
                    "Change log"):
        assert f"## {heading}" not in text
