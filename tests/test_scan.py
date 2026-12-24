"""parbake_v2/tests/test_scan.py - tests for scanning one collection directory (scan.py)

Each test builds a small directory; expected values can be counted by hand.

Authors: Melanie Cornelius
"""

import gzip
import json
import os
from pathlib import Path

import pytest

import scan
from describe_csv import describe_csv
from parbakery import main, make_command_line
from scan import (
    MANIFEST_NAME,
    WRITING_SUFFIX,
    is_machine_name,
    leftover_staging,
    reads_whole_file,
    scan_directory,
    work_paths,
)
from settings import CHECKPOINT_DIRECTORY_NAME, STAGING_PREFIX


def settings(**changes):
    """Return scan settings with the defaults, changed as given."""
    base = {"separator": ",", "preview_rows": 1000, "batch_size": None,
            "values_tracked": 1000, "values_shown": 10, "skip_identifier_check": False}
    base.update(changes)
    return base


def write_csv(path, rows, header="node,watts"):
    """Write a CSV of rows numbered lines; gzip it if the name ends in .gz."""
    text = header + "\n" + "".join(f"n{row % 4},{row}\n" for row in range(rows))
    if path.name.endswith(".gz"):
        path.write_bytes(gzip.compress(text.encode("utf-8")))
    else:
        path.write_text(text)
    return path


@pytest.fixture
def collection(tmp_path):
    """Return a directory: two CSVs, a note, and a subdirectory holding a CSV."""
    directory = tmp_path / "power_logs"
    directory.mkdir()
    write_csv(directory / "a.csv", 5)
    write_csv(directory / "b.csv.gz", 7)
    (directory / "notes.txt").write_text("not data")
    (directory / "older").mkdir()
    write_csv(directory / "older" / "c.csv", 3)
    return directory


def measured(output, name):
    """Return one file's stored measurements."""
    return json.loads(work_paths(output, Path(name))["measured"].read_text())


def test_every_csv_is_measured_and_everything_else_listed(collection, tmp_path):
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    assert [entry["name"] for entry in manifest["files"]] == ["a.csv", "b.csv.gz"]
    assert all(entry["ok"] for entry in manifest["files"])
    assert manifest["other_files"] == ["notes.txt"]
    assert manifest["subdirectories"] == ["older"]
    output = tmp_path / "out" / "power_logs"
    assert measured(output, "a.csv")["file"]["rows_read"] == 5
    assert measured(output, "b.csv.gz")["file"]["rows_read"] == 7
    assert not (output / "work" / "c.csv.measured.json").exists()


def test_the_manifest_is_on_disk_and_matches_what_was_returned(collection, tmp_path):
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    on_disk = json.loads((tmp_path / "out" / "power_logs" / MANIFEST_NAME).read_text())
    assert on_disk == manifest
    assert on_disk["directory"] == str(collection.resolve())
    assert on_disk["rows_read_per_file"] == 1000


def test_files_with_the_same_stem_do_not_collide(tmp_path):
    directory = tmp_path / "jobs"
    directory.mkdir()
    write_csv(directory / "jobs.csv", 3)
    write_csv(directory / "jobs.csv.gz", 9)
    scan_directory(directory, tmp_path / "out", settings(), workers=1)
    output = tmp_path / "out" / "jobs"
    assert measured(output, "jobs.csv")["file"]["rows_read"] == 3
    assert measured(output, "jobs.csv.gz")["file"]["rows_read"] == 9


def test_no_partial_files_are_left_behind(collection, tmp_path):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    assert not list((tmp_path / "out").rglob(f"*{WRITING_SUFFIX}"))


def test_the_machine_goes_in_front_of_the_directory_name(collection, tmp_path):
    manifest = scan_directory(collection, tmp_path / "out", settings(), machine="POLARIS",
                              workers=1)
    assert manifest["collection"] == "POLARIS_power_logs"
    assert manifest["machine"] == "POLARIS"
    assert (tmp_path / "out" / "POLARIS_power_logs" / MANIFEST_NAME).is_file()


@pytest.mark.parametrize("text, safe", [
    ("POLARIS", True), ("theta-gpu", True), ("AURORA_2", True),
    ("", False), ("two words", False), ("../up", False), ("a/b", False),
])
def test_machine_names_must_be_safe_in_a_file_name(text, safe):
    assert is_machine_name(text) is safe


def test_the_command_line_refuses_an_unsafe_machine_name(collection):
    with pytest.raises(SystemExit):
        make_command_line().parse_args(["scan", str(collection), "--machine", "../up"])


def test_whole_file_is_true_only_when_the_read_reached_the_end():
    assert reads_whole_file(5, 1000)
    assert not reads_whole_file(1000, 1000)
    assert reads_whole_file(1000, None)


def test_a_preview_shorter_than_the_file_is_not_a_whole_file(tmp_path):
    directory = tmp_path / "big"
    directory.mkdir()
    write_csv(directory / "long.csv", 50)
    write_csv(directory / "short.csv", 5)
    manifest = scan_directory(directory, tmp_path / "out", settings(preview_rows=10),
                              workers=1)
    whole = {entry["name"]: entry["whole_file"] for entry in manifest["files"]}
    assert whole == {"long.csv": False, "short.csv": True}


def test_a_broken_file_is_recorded_and_the_scan_goes_on(collection, tmp_path):
    (collection / "broken.csv.gz").write_bytes(b"this is not gzip")
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    by_name = {entry["name"]: entry for entry in manifest["files"]}
    assert not by_name["broken.csv.gz"]["ok"]
    assert by_name["broken.csv.gz"]["problem"]
    assert by_name["a.csv"]["ok"] and by_name["b.csv.gz"]["ok"]
    paths = work_paths(tmp_path / "out" / "power_logs", Path("broken.csv.gz"))
    assert not paths["measured"].exists()
    assert "Could not read" in paths["report"].read_text()


def test_a_failed_reread_removes_the_old_measurements(collection, tmp_path):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    (collection / "b.csv.gz").write_bytes(b"corrupted since")
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    assert not {entry["name"]: entry for entry in manifest["files"]}["b.csv.gz"]["ok"]
    paths = work_paths(tmp_path / "out" / "power_logs", Path("b.csv.gz"))
    assert not paths["measured"].exists()


def test_an_unchanged_file_is_kept_not_read_again(collection, tmp_path):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    stored = work_paths(tmp_path / "out" / "power_logs", Path("a.csv"))["measured"]
    written_at = stored.stat().st_mtime_ns
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    assert all(entry["reused"] for entry in manifest["files"])
    assert stored.stat().st_mtime_ns == written_at
    assert manifest["files"][0]["rows_read"] == 5


def test_a_changed_file_is_read_again(collection, tmp_path):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    write_csv(collection / "a.csv", 6)
    # Same second as the first write would hide the change from the mtime.
    os.utime(collection / "a.csv", (1_000_000_000, 1_000_000_000))
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    by_name = {entry["name"]: entry for entry in manifest["files"]}
    assert not by_name["a.csv"]["reused"]
    assert by_name["a.csv"]["rows_read"] == 6
    assert by_name["b.csv.gz"]["reused"]


def test_a_same_size_rewrite_in_the_same_second_is_read_again(collection, tmp_path):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    (collection / "a.csv").write_text((collection / "a.csv").read_text().replace("n1", "m1"))
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1)
    assert not manifest["files"][0]["reused"]


@pytest.mark.parametrize("change", [
    {"preview_rows": 3}, {"values_tracked": 2}, {"values_shown": 1},
    {"skip_identifier_check": True}, {"separator": ";"},
])
def test_a_setting_that_changes_measurements_reads_again(collection, tmp_path, change):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    manifest = scan_directory(collection, tmp_path / "out", settings(**change), workers=1)
    assert not any(entry["reused"] for entry in manifest["files"])


def test_rescan_reads_everything_again(collection, tmp_path):
    scan_directory(collection, tmp_path / "out", settings(), workers=1)
    manifest = scan_directory(collection, tmp_path / "out", settings(), workers=1, rescan=True)
    assert not any(entry["reused"] for entry in manifest["files"])


def test_parallel_and_staged_scans_measure_the_same(collection, tmp_path):
    scan_directory(collection, tmp_path / "one", settings(), workers=1)
    staging_parent = tmp_path / "local"
    scan_directory(collection, tmp_path / "two", settings(), workers=2,
                   stage_locally=True, staging_parent=staging_parent)
    for name in ("a.csv", "b.csv.gz"):
        first = measured(tmp_path / "one" / "power_logs", name)
        second = measured(tmp_path / "two" / "power_logs", name)
        assert first["columns"] == second["columns"]
        assert first["key"] == second["key"]
    assert list(staging_parent.iterdir()) == []


def test_checkpoints_are_removed_after_a_clean_scan(tmp_path):
    directory = tmp_path / "long"
    directory.mkdir()
    write_csv(directory / "long.csv", 3000)
    scan_directory(directory, tmp_path / "out", settings(preview_rows=None, batch_size=200),
                   workers=1, checkpoint_every=500)
    assert not (tmp_path / "out" / "long" / CHECKPOINT_DIRECTORY_NAME).exists()


def test_a_killed_scan_keeps_finished_files_and_resumes_the_rest(tmp_path, monkeypatch):
    directory = tmp_path / "logs"
    directory.mkdir()
    write_csv(directory / "a.csv", 300)
    write_csv(directory / "b.csv", 3000)
    chosen = settings(preview_rows=None, batch_size=200)
    real_describe = scan.describe_csv

    def killed_partway_through_b(path, **options):
        """Stop like Ctrl-C once b.csv has a checkpoint."""
        if Path(options["record_as"]).name == "b.csv":
            store = options["checkpoints"]

            def stop(rows, seconds):
                if store.outstanding():
                    raise KeyboardInterrupt
            options["on_progress"] = stop
        return real_describe(path, **options)

    monkeypatch.setattr(scan, "describe_csv", killed_partway_through_b)
    with pytest.raises(KeyboardInterrupt):
        scan_directory(directory, tmp_path / "out", chosen, workers=1, checkpoint_every=500)
    monkeypatch.undo()

    output = tmp_path / "out" / "logs"
    assert not (output / MANIFEST_NAME).exists()
    assert work_paths(output, Path("a.csv"))["measured"].exists()
    assert not work_paths(output, Path("b.csv"))["measured"].exists()

    manifest = scan_directory(directory, tmp_path / "out", chosen, workers=1,
                              checkpoint_every=500)
    by_name = {entry["name"]: entry for entry in manifest["files"]}
    assert by_name["a.csv"]["reused"]
    assert measured(output, "b.csv")["file"]["resumed_from_row"]
    straight = describe_csv(directory / "b.csv", batch_size=200)
    assert measured(output, "b.csv")["columns"] == straight["columns"]


def test_staging_left_by_a_killed_run_is_reported_not_deleted(tmp_path):
    old = tmp_path / f"{STAGING_PREFIX}old"
    old.mkdir()
    (old / "copy.csv").write_text("12345")
    (tmp_path / "unrelated").mkdir()
    assert leftover_staging(tmp_path) == [(old, 5)]
    assert old.exists()


def test_the_command_line_runs_a_scan(collection, tmp_path, capsys):
    main(["scan", str(collection), "--out", str(tmp_path / "out"), "--machine", "POLARIS",
          "--preview", "3", "--workers", "1"])
    assert "POLARIS_power_logs.par.cfdc.md" in capsys.readouterr().out
    manifest = json.loads((tmp_path / "out" / "POLARIS_power_logs" / MANIFEST_NAME).read_text())
    assert manifest["rows_read_per_file"] == 3
    assert [entry["rows_read"] for entry in manifest["files"]] == [3, 3]


def test_full_overrides_preview(collection, tmp_path):
    main(["scan", str(collection), "--out", str(tmp_path / "out"), "--preview", "3",
          "--full", "--workers", "1"])
    manifest = json.loads((tmp_path / "out" / "power_logs" / MANIFEST_NAME).read_text())
    assert manifest["rows_read_per_file"] is None
    assert [entry["rows_read"] for entry in manifest["files"]] == [5, 7]
