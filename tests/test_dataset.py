"""parbake_v2/tests/test_dataset.py - tests for reading one dataset against its CFDC (dataset.py)

Authors: Melanie Cornelius
"""

import dataclasses
import gzip
import hashlib
import json
import stat
import sys

import pytest

from cardformat.croissant import CONTEXT, CROISSANT_1_1, PARBAKED_CONFORMS_TO
from cards import FDC_CRITERIA
from dataset import DATASET_NAME, NotAFinishedCard, measure_dataset, read_card
from parbakery import main
from test_readiness import FAKE


def card(tmp_path, conforms=(CROISSANT_1_1, FDC_CRITERIA), card_id="POLARIS/DJC"):
    """Write a minimal finished CFDC; return its path."""
    path = tmp_path / "POLARIS_DJC.cfdc.json"
    path.write_text(json.dumps({
        "@context": CONTEXT, "conformsTo": list(conforms), "version": "1.0.0", "name": "POLARIS DJC",
        "fdc:card": {"kind": "collection", "formatVersion": 1, "id": card_id},
        "recordSet": [{"@id": "records", "field": [{"name": "node"}, {"name": "watts"}]}]}))
    return path


@pytest.fixture
def data(tmp_path):
    """Write a 3,000-row gzipped dataset; return its path."""
    path = tmp_path / "power_2024.csv.gz"
    path.write_bytes(gzip.compress(("node,watts\n" + "".join(
        f"n{row % 4},{row}\n" for row in range(3000))).encode()))
    return path


@pytest.mark.parametrize("conforms, card_id", [
    ((PARBAKED_CONFORMS_TO,), "POLARIS/DJC"),
    ((CROISSANT_1_1,), "POLARIS/DJC"),
    ((CROISSANT_1_1, FDC_CRITERIA), None),
])
def test_only_a_finished_collection_card_is_accepted(tmp_path, conforms, card_id):
    with pytest.raises(NotAFinishedCard):
        read_card(card(tmp_path, conforms, card_id))


def test_the_file_is_read_in_full_and_its_stored_bytes_hashed(tmp_path, data):
    record = measure_dataset(data, card(tmp_path), tmp_path / "out", batch_size=500, aidrin=None)
    assert record["outcome"]["rows_read"] == 3000
    assert record["outcome"]["whole_file"]
    assert record["file"]["sha256"] == hashlib.sha256(data.read_bytes()).hexdigest()
    assert record["file"]["size_in_bytes"] == data.stat().st_size
    assert record["card"]["id"] == "POLARIS/DJC"
    assert record["card"]["version"] == "1.0.0"
    output = tmp_path / "out" / "power_2024"
    assert json.loads((output / DATASET_NAME).read_text()) == json.loads(
        json.dumps(record, default=dataclasses.asdict))
    assert (output / "work" / "power_2024.csv.gz.measured.json").exists()


def test_a_draft_card_stops_the_command(tmp_path, data):
    with pytest.raises(SystemExit):
        main(["dataset", str(data), "--card", str(card(tmp_path, (PARBAKED_CONFORMS_TO,))),
              "--out", str(tmp_path / "out")])


def test_the_command_line_reads_a_dataset(tmp_path, data, capsys):
    main(["dataset", str(data), "--card", str(card(tmp_path)), "--out", str(tmp_path / "out"),
          "--no-aidrin"])
    assert "3,000 rows read" in capsys.readouterr().out


def test_a_missing_aidrin_stops_the_command_before_the_read(tmp_path, data):
    with pytest.raises(SystemExit, match="aidrin not found: no-such-aidrin"):
        main(["dataset", str(data), "--card", str(card(tmp_path)), "--out", str(tmp_path / "out"),
              "--aidrin", "no-such-aidrin"])
    assert not (tmp_path / "out").exists()


def install(tmp_path, script):
    """Write an executable bin/aidrin under tmp_path."""
    (tmp_path / "bin").mkdir()
    path = tmp_path / "bin" / "aidrin"
    path.write_text(script)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def test_a_relative_aidrin_path_is_run_from_the_work_directory(tmp_path, data, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    install(tmp_path, FAKE)
    main(["dataset", str(data), "--card", str(card(tmp_path)), "--out", "out", "--aidrin", "bin/aidrin"])
    assert "readiness: 8 computed, 0 failed" in capsys.readouterr().out


def test_every_aidrin_metric_failing_is_warned(tmp_path, data, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    install(tmp_path, f"#!{sys.executable}\nimport sys\nsys.exit('broken')\n")
    main(["dataset", str(data), "--card", str(card(tmp_path)), "--out", "out", "--aidrin", "bin/aidrin"])
    assert "warning: every AIDRIN metric failed" in capsys.readouterr().err
