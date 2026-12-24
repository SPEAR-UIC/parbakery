"""parbake_v2/scan.py - measure one collection directory

One directory is one collection; subdirectories are listed, not entered.
Writes, under <out>/<NAME>/:
    scan.json                  every entry in the directory and its outcome
    collection.json            shared columns, differing files, combined measurements, suggestions
    NAME.par.cfdc.json, .md    the CFDC draft
    work/<file>.measured.json  one file's measurements; written last, so it marks the file done
    work/<file>.txt            the readable report, or the traceback
A file is re-read only if it or a measuring setting changed. All writes are atomic.

Authors: Melanie Cornelius
"""

import datetime
import io
import json
import os
import re
import sys
import textwrap
import traceback
from contextlib import ExitStack, redirect_stdout
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Optional

from cardformat import card_suffix
from cards import CFDC_DRAFT, CFDC_DRAFT_MARKDOWN_SUFFIX
from cfdc import draft_files
from checkpoints import CheckpointStore, fingerprint_settings, fingerprint_source
from collection import summarize_collection
from describe_csv import describe_csv
from identifiers import IdentifierCheck
from progress import ProgressDisplay, print_key
from reporting import describe_bytes, print_report
from settings import CHECKPOINT_DIRECTORY_NAME, CHECKPOINT_EVERY_ROWS, GENERATED_BY, STAGING_PREFIX
from sources import estimate_row_count, find_files
from staging import StagingArea, staged_copy, staging_location
from suggestions import suggest
from workers import apply, describe_error, run_pool, send, worker_count

# Bump when scan.json or .measured.json change shape; older work is then re-read.
SCAN_FORMAT = 4
MANIFEST_NAME = "scan.json"
COLLECTION_NAME = "collection.json"
WORK_DIRECTORY = "work"
MEASURED_SUFFIX = ".measured.json"
REPORT_SUFFIX = ".txt"
WRITING_SUFFIX = ".writing"


@dataclass
class Scan:
    """Settings every file of a scan is read with; plain data, so it pickles."""
    directory: Path
    output: Path
    settings: dict
    checkpoint_directory: Optional[Path] = None
    checkpoint_every: int = CHECKPOINT_EVERY_ROWS
    staging_root: Optional[Path] = None

    def checkpoints(self):
        """Return the checkpoint store; disabled without a directory."""
        return CheckpointStore(self.checkpoint_directory,
                               enabled=self.checkpoint_directory is not None,
                               every_rows=self.checkpoint_every)


def is_machine_name(text):
    """Return whether text is ASCII letters, digits, _ and - only."""
    return re.fullmatch(r"[A-Za-z0-9_-]+", text) is not None


def collection_name(directory, machine=None):
    """Return MACHINE_DIRECTORY, or DIRECTORY without a machine."""
    return f"{machine}_{directory.name}" if machine else directory.name


def work_paths(output, data_file):
    """Return the measured and report paths for one data file."""
    # Full name, not stem: jobs.csv and jobs.csv.gz must not collide.
    work = output / WORK_DIRECTORY
    return {"measured": work / f"{data_file.name}{MEASURED_SUFFIX}",
            "report": work / f"{data_file.name}{REPORT_SUFFIX}"}


def measurement_key(data_file, settings):
    """Return what must match for stored measurements to be reused."""
    measuring = fingerprint_settings(settings["separator"], settings["values_tracked"],
                                     settings["preview_rows"])
    measuring["values_shown"] = settings["values_shown"]
    measuring["identifier_check"] = not settings["skip_identifier_check"]
    return {"scan_format": SCAN_FORMAT, "source": fingerprint_source(data_file),
            "settings": measuring}


def write_atomically(path, text):
    """Write text to path via a temporary name."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + WRITING_SUFFIX)
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def earlier_measurements(output, data_file, settings):
    """Return stored measurements still valid for this file and settings, else None."""
    try:
        stored = json.loads(work_paths(output, data_file)["measured"].read_text(encoding="utf-8"))
        current = measurement_key(data_file, settings)
    except (OSError, ValueError):
        return None
    return stored if stored.get("key") == current else None


def reads_whole_file(rows_read, preview_rows):
    """Return whether the read reached the end of the file."""
    # A file of exactly preview_rows rows cannot be told apart, so it reads as False.
    return preview_rows is None or rows_read < preview_rows


def outcome_from(name, measured, reused):
    """Return the scan.json entry for a measured file."""
    facts = measured["file"]
    return {
        "name": name,
        "ok": True,
        "reused": reused,
        "rows_read": facts["rows_read"],
        "whole_file": reads_whole_file(facts["rows_read"],
                                       measured["key"]["settings"]["preview_rows"]),
        "column_count": facts["column_count"],
        "size_in_bytes": facts["size_in_bytes"],
        "seconds": 0.0 if reused else facts["seconds_taken"],
        "measured": f"{WORK_DIRECTORY}/{name}{MEASURED_SUFFIX}",
    }


def measure_one(path, original, scan, on_progress=None):
    """Measure path as original, write its work files, return its outcome; never raise."""
    paths = work_paths(scan.output, original)
    settings = scan.settings
    try:
        key = measurement_key(original, settings)
        result = describe_csv(
            path,
            separator=settings["separator"],
            preview_rows=settings["preview_rows"],
            batch_size=settings["batch_size"],
            values_tracked=settings["values_tracked"],
            values_shown=settings["values_shown"],
            identifier_check=None if settings["skip_identifier_check"] else IdentifierCheck(),
            on_progress=on_progress,
            checkpoints=scan.checkpoints(),
            record_as=original,
        )
    except Exception as problem:
        write_atomically(paths["report"], f"Could not read {original}\n\n{traceback.format_exc()}")
        # A stale success must not outlive a failed re-read.
        paths["measured"].unlink(missing_ok=True)
        return {"name": original.name, "ok": False, "problem": describe_error(problem)}

    report = io.StringIO()
    with redirect_stdout(report):
        print_report(result, settings["values_shown"])
    write_atomically(paths["report"], report.getvalue())

    measured = {"key": key, "measured_by": GENERATED_BY, "file": result["file"],
                "columns": result["columns"], "identifiers": result["identifiers"]}
    write_atomically(paths["measured"], json.dumps(measured, indent=1, default=str))
    return outcome_from(original.name, measured, reused=False)


def display_fields(outcome):
    """Return the progress display fields for a finished file."""
    if not outcome["ok"]:
        return {"state": "failed", "note": outcome["problem"][:60]}
    return {"state": "done", "rows_read": outcome["rows_read"],
            "seconds": outcome["seconds"], "note": f"{outcome['column_count']} cols"}


def estimated_rows_for(path, settings):
    """Return the row estimate for the progress bar, capped at the preview."""
    estimate = estimate_row_count(path)
    if settings["preview_rows"] is not None and estimate is not None:
        return min(estimate, settings["preview_rows"])
    return estimate


def measure_file(data_file, scan, report):
    """Stage if asked, measure, and report progress through report()."""
    if scan.staging_root:
        report("copying")
    with staged_copy(scan.staging_root, data_file) as (path, problem):
        if scan.staging_root:
            # Cheap on the local copy, slow on the shared filesystem.
            report("estimate", estimated_rows_for(path, scan.settings))
        report("start")
        outcome = measure_one(path, data_file, scan,
                              on_progress=lambda rows, seconds: report("progress", rows, seconds))
    if problem is not None:
        outcome["staging_problem"] = describe_error(problem)
    report("finished", display_fields(outcome))
    return outcome


def measure_in_worker(job, messages):
    """Measure one (data_file, scan) job in a worker process."""
    data_file, scan = job
    return measure_file(data_file, scan, partial(send, messages, data_file.name))


def report_to_display(display, name, kind, payload=0, seconds=0.0):
    """Apply one progress message and redraw."""
    apply(display, (kind, name, payload, seconds))
    display.draw(force=kind in ("copying", "finished"))


def measure_in_parallel(data_files, scan, workers, display):
    """Measure files in a worker pool; return outcomes in file order."""
    futures = run_pool(measure_in_worker, [(data_file, scan) for data_file in data_files],
                       workers, display)
    outcomes = []
    for data_file, future in zip(data_files, futures):
        try:
            outcomes.append(future.result())
        except Exception as problem:
            # The worker died rather than returning a failure.
            outcomes.append({"name": data_file.name, "ok": False,
                             "problem": f"worker failed: {describe_error(problem)}"})
            display.update(data_file.name, state="failed",
                           note=f"worker failed: {type(problem).__name__}")
    return outcomes


def measure_files(data_files, scan, workers, staging_parent, stage_locally):
    """Measure files under a progress display; return outcomes in file order."""
    # When staging, each worker estimates from its local copy instead.
    estimates = {} if stage_locally else {
        data_file.name: estimated_rows_for(data_file, scan.settings) for data_file in data_files}
    display = ProgressDisplay([data_file.name for data_file in data_files], estimates,
                              stream=sys.stdout, workers=workers)
    display.draw(force=True)
    with ExitStack() as cleanup:
        if stage_locally:
            scan.staging_root = cleanup.enter_context(StagingArea(staging_parent)).root
        if workers == 1:
            outcomes = [measure_file(data_file, scan,
                                     partial(report_to_display, display, data_file.name))
                        for data_file in data_files]
        else:
            outcomes = measure_in_parallel(data_files, scan, workers, display)
    display.finish()
    return outcomes


def now_text():
    """Return the local time as ISO 8601, to the second."""
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def leftover_staging(parent):
    """Return (path, bytes) for each staging directory already under parent."""
    # Reported, never deleted: another run on this node may own it.
    return [(entry, sum(item.stat().st_size for item in entry.rglob("*") if item.is_file()))
            for entry in sorted(Path(parent).glob(f"{STAGING_PREFIX}*")) if entry.is_dir()]


def announce(scan, name, to_read, reused, other_files, subdirectories, workers, staging):
    """Print what the scan will do."""
    # A silent run over a thousand files looks hung.
    preview = scan.settings["preview_rows"]
    print(f"Scanning {scan.directory} as collection {name}")
    print(f"  {len(to_read) + len(reused)} CSV, {len(other_files)} other, "
          f"{len(subdirectories)} subdirectories (not entered)")
    if reused:
        print(f"  {len(reused)} unchanged since the last scan; {len(to_read)} to read")
    print("  reading " + ("every row" if preview is None else f"the first {preview:,} rows")
          + f", {workers} worker(s)")
    if not scan.checkpoint_directory:
        print("  checkpointing off")
    elif waiting := scan.checkpoints().outstanding():
        print(f"  {len(waiting)} checkpoint(s) from an earlier run will resume")
    if staging:
        print(f"  staging each file in {staging}")
        for leftover, size in leftover_staging(staging):
            print(f"  warning: {leftover} ({describe_bytes(size)}) left by a killed run; "
                  "delete it if no other run on this node uses it")
    if to_read:
        print()
        print_key(staging=bool(staging))
    print()


def write_collection(output, manifest):
    """Write scan.json, collection.json and the CFDC draft; return the collection summary."""
    name = manifest["collection"]
    write_atomically(output / MANIFEST_NAME, json.dumps(manifest, indent=1))
    summary = summarize_collection(output, manifest)
    summary["suggestions"] = suggest(summary)
    write_atomically(output / COLLECTION_NAME, json.dumps(summary, indent=1))
    card, markdown = draft_files(manifest, summary)
    write_atomically(output / f"{name}{card_suffix(CFDC_DRAFT)}", card)
    write_atomically(output / f"{name}{CFDC_DRAFT_MARKDOWN_SUFFIX}", markdown)
    return summary


def scan_directory(directory, output_root, settings, machine=None, workers=None,
                   checkpoints=True, checkpoint_every=CHECKPOINT_EVERY_ROWS,
                   checkpoint_directory=None, stage_locally=False, staging_parent=None,
                   rescan=False):
    """Measure every CSV in directory into <output_root>/<NAME>/; return scan.json's content."""
    started_at = now_text()
    directory = Path(directory).resolve()
    name = collection_name(directory, machine)
    output = Path(output_root) / name
    output.mkdir(parents=True, exist_ok=True)
    checkpoint_directory = (Path(checkpoint_directory or output / CHECKPOINT_DIRECTORY_NAME)
                            if checkpoints else None)
    scan = Scan(directory, output, settings, checkpoint_directory, checkpoint_every)

    csv_files, other_files = find_files(directory)
    subdirectories = sorted(entry.name for entry in directory.iterdir() if entry.is_dir())
    to_read, outcomes = [], {}
    for data_file in csv_files:
        earlier = None if rescan else earlier_measurements(output, data_file, settings)
        if earlier is None:
            to_read.append(data_file)
        else:
            outcomes[data_file] = outcome_from(data_file.name, earlier, reused=True)

    workers = worker_count(workers, len(to_read)) if to_read else 1
    staging = staging_location(staging_parent) if stage_locally else None
    announce(scan, name, to_read, outcomes, other_files, subdirectories, workers, staging)
    read = measure_files(to_read, scan, workers, staging_parent, stage_locally) if to_read else []
    outcomes.update(zip(to_read, read))

    manifest = {
        "scan_format": SCAN_FORMAT,
        "collection": name,
        "directory": str(directory),
        "machine": machine,
        "scanned_at": started_at,
        "finished_at": now_text(),
        "scanned_by": GENERATED_BY,
        "rows_read_per_file": settings["preview_rows"],
        "settings": {key: settings[key] for key in ("separator", "preview_rows", "values_tracked",
                                                    "values_shown", "skip_identifier_check")},
        "files": [outcomes[data_file] for data_file in csv_files],
        "other_files": [other.name for other in other_files],
        "subdirectories": subdirectories,
    }
    summary = write_collection(output, manifest)

    failed = [outcome for outcome in manifest["files"] if not outcome["ok"]]
    # Kept after a failure, so the next run resumes.
    if checkpoint_directory and not failed:
        CheckpointStore(checkpoint_directory).clear()
    print_summary(output, manifest["files"], failed, read, summary)
    return manifest


def describe_difference(differing):
    """Return one line saying how a file's columns differ."""
    if differing["reordered"]:
        return "same columns, different order"
    return "; ".join(
        f"{len(differing[kind])} {kind} ("
        + textwrap.shorten(", ".join(differing[kind]), width=80, placeholder=" ...") + ")"
        for kind in ("missing", "extra") if differing[kind])


def print_summary(output, outcomes, failed, read, summary):
    """Print what the scan did."""
    print()
    for outcome in read:
        if outcome.get("staging_problem"):
            print(f"  {outcome['name']}: not staged, read in place ({outcome['staging_problem']})")
    kept = sum(1 for outcome in outcomes if outcome.get("reused"))
    print(f"  {len(outcomes) - len(failed) - kept} read, {kept} kept, {len(failed)} failed")
    for outcome in failed:
        print(f"    {outcome['name']}: {outcome['problem']}")
    print(f"  {summary['files_matching']} of {summary['files_measured']} share the collection's "
          f"{len(summary['columns'])} columns")
    for differing in summary["files_differing"]:
        print(f"    {differing['name']}: {describe_difference(differing)}")
    print(f"\nWrote {output / MANIFEST_NAME}\n      {output / COLLECTION_NAME}"
          f"\n      {output / (output.name + card_suffix(CFDC_DRAFT))}"
          f"\n      {output / (output.name + CFDC_DRAFT_MARKDOWN_SUFFIX)}")
