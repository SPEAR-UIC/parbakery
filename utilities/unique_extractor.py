#!/usr/bin/env python3
"""Pull the distinct values of one column out of every CSV in a directory.

    python3 utilities/unique_extractor.py /path/to/data --column USERNAME --out usernames.csv

Each file is read by its own worker, which keeps only the one column and
returns that file's distinct values. The parent writes them to --out as each
file finishes, so a value found in several files appears once per file. Run
dedupe_values.py on the result for the values across all files.

The output is a one-column CSV, header first, so a value holding a comma or a
newline survives the trip. Values are read as text exactly as written: "NA"
stays "NA", and a blank cell is kept as an empty value.

On Lustre and similar, add --batch-local-copies: each worker copies its file
to local disk ($TMPDIR, or --local-copy-dir), reads the copy, and deletes it
before taking the next, so there are never more copies than workers.

Borrows parbake's file discovery, local copying, and progress display from
the parbake directory above this one.
"""

import argparse
import csv
import os
import sys
import time
from contextlib import ExitStack
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import gettempdir

PARBAKE_DIRECTORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PARBAKE_DIRECTORY))

import pandas  # noqa: E402

from parbakery import (  # noqa: E402
    StagingArea, _drain, _pool_context, find_files, read_argument_file_line,
    staged_copy, worker_count,
)
from progress import ProgressDisplay  # noqa: E402
from settings import LITERAL_READ_SETTINGS, MAXIMUM_BATCH_ROWS  # noqa: E402
from sources import estimate_row_count  # noqa: E402

# Only one column is kept, so a batch can be the largest parbake allows.
ROWS_PER_BATCH = MAXIMUM_BATCH_ROWS


def distinct_values_in_file(job):
    """The distinct values of one column in one file. Runs in a worker process.

    With a staging directory, this worker copies its file there, reads the
    copy, and deletes it before taking its next file -- parbake's
    --batch-local-copies, reused as is.
    """
    csv_file, column, separator, progress_queue, staging_root = job

    if staging_root is None:
        outcome = read_column(csv_file, csv_file.name, column, separator, progress_queue)
    else:
        progress_queue.put(("copying", csv_file.name, 0, 0.0))
        with staged_copy(staging_root, csv_file) as (read_path, problem):
            outcome = read_column(read_path, csv_file.name, column, separator,
                                  progress_queue)
        if problem is not None:
            outcome["staging_problem"] = f"{type(problem).__name__}: {problem}"
    outcome["file"] = csv_file
    return outcome


def read_column(read_path, shown_name, column, separator, progress_queue):
    """Read one column of one file into a set, reporting progress as it goes.

    Returns a dict with "ok", and either "values" (a set) or "problem".
    Progress goes to the parent in the same messages parbake uses, so parbake's
    _drain can fold them into the display. The display is keyed by the name of
    the file asked for, which is not the file read when a copy was made.
    """
    started_at = time.monotonic()

    # Estimated here, not in the parent: up front it would open every file on
    # the shared filesystem one after another before any worker started. When
    # the file was copied, this reads the cheap local copy.
    progress_queue.put(("estimate", shown_name, estimate_row_count(read_path), 0.0))
    progress_queue.put(("start", shown_name, 0, 0.0))

    values = set()
    rows_read = 0
    try:
        batches = pandas.read_csv(read_path, sep=separator, usecols=[column],
                                  chunksize=ROWS_PER_BATCH, **LITERAL_READ_SETTINGS)
        for batch in batches:
            values.update(batch[column])
            rows_read += len(batch)
            progress_queue.put(("progress", shown_name, rows_read, 0.0))
    except Exception as problem:
        # Includes a file without the column: pandas raises ValueError for that.
        outcome = {"ok": False, "problem": f"{type(problem).__name__}: {problem}"}
    else:
        outcome = {"ok": True, "values": values}

    outcome.update(rows_read=rows_read, seconds=time.monotonic() - started_at)
    # Finished is reported by the parent, which has the note to show with it.
    return outcome


def show_finished(display, outcome):
    """Mark one file done or failed on the display."""
    name = outcome["file"].name
    if outcome["ok"]:
        display.update(name, state="done", rows_read=outcome["rows_read"],
                       seconds=outcome["seconds"],
                       note=f"{len(outcome['values']):,} distinct")
    else:
        display.update(name, state="failed", note=outcome["problem"][:60])


def extract(csv_files, column, separator, workers, output_path, staging_root=None):
    """Read every file and write each one's distinct values to output_path.

    With staging_root set, each worker copies its file there before reading it.
    Returns the outcomes, minus their value sets, in file order.
    """
    display = ProgressDisplay([csv_file.name for csv_file in csv_files],
                              stream=sys.stdout, workers=workers)
    display.draw(force=True)

    outcomes = []
    context = _pool_context()
    with open(output_path, "w", newline="", encoding="utf-8") as output, \
            context.Manager() as manager:
        writer = csv.writer(output)
        writer.writerow([column])

        progress_queue = manager.Queue()
        jobs = [(csv_file, column, separator, progress_queue, staging_root)
                for csv_file in csv_files]

        with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
            futures = {pool.submit(distinct_values_in_file, job): job[0] for job in jobs}
            waiting = set(futures)

            while waiting:
                finished = [future for future in waiting if future.done()]
                # Drained after looking for finished files, not before: a
                # finished worker's last progress message is already queued,
                # and read later it would flip its file back to "reading".
                _drain(progress_queue, display)
                for future in finished:
                    waiting.discard(future)
                    try:
                        outcome = future.result()
                    except Exception as problem:
                        # A worker that died rather than returning a failure.
                        outcome = {"ok": False, "file": futures[future], "rows_read": 0,
                                   "problem": f"worker failed: {type(problem).__name__}"}
                    # Written by the parent alone, as each file finishes, so
                    # no two processes ever append to the output at once.
                    if outcome["ok"]:
                        writer.writerows([value] for value in outcome["values"])
                        output.flush()
                    show_finished(display, outcome)
                    outcome["distinct"] = len(outcome.pop("values", ()))
                    outcomes.append(outcome)
                display.draw()
                time.sleep(0.05)

            # Progress messages that were still queued when the last file finished.
            _drain(progress_queue, display)
    display.finish()

    by_file = {outcome["file"]: outcome for outcome in outcomes}
    return [by_file[csv_file] for csv_file in csv_files]


def main():
    # Flags can come from a file, as with parbakery.py: `@lustre.args`.
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     fromfile_prefix_chars="@")
    parser.convert_arg_line_to_args = read_argument_file_line
    parser.add_argument("directory", help="directory of CSVs (subdirectories are not entered)")
    parser.add_argument("--column", required=True, help="the column to pull values from")
    parser.add_argument("--out", required=True, help="where to write the values (a CSV)")
    parser.add_argument("--workers", type=int, default=None, metavar="N",
                        help="files read at once, one process each (default: up to 8, "
                             "capped by CPU count and file count)")
    parser.add_argument("--separator", default=",", help="field separator (default: ,)")
    parser.add_argument("--batch-local-copies", action="store_true",
                        help="have each worker copy its file to local disk and read it "
                             "there, as parbake does; for Lustre and similar. Never "
                             "more copies on local disk than workers.")
    parser.add_argument("--local-copy-dir", metavar="DIR", default=None,
                        help="where --batch-local-copies puts the copies "
                             "(default: $TMPDIR)")
    arguments = parser.parse_args()

    directory = Path(arguments.directory).resolve()
    if not directory.is_dir():
        raise SystemExit(f"Not a directory: {directory}")
    csv_files, _other_files = find_files(directory)
    if not csv_files:
        raise SystemExit(f"No CSV files in {directory}")

    workers = worker_count(arguments.workers, len(csv_files))
    print(f"Reading column {arguments.column!r} from {len(csv_files):,} CSV file(s) "
          f"in {directory}")
    print(f"  {workers} worker(s)")
    if arguments.batch_local_copies:
        where = arguments.local_copy_dir or os.environ.get("TMPDIR") or gettempdir()
        print(f"  each worker copies its file to {where} first, reads it there, "
              "then deletes it")
    print()

    # One staging directory for the whole run, made and removed here: a worker
    # killed mid-copy cannot clean up after itself.
    with ExitStack() as cleanup:
        staging_root = None
        if arguments.batch_local_copies:
            staging_root = cleanup.enter_context(
                StagingArea(arguments.local_copy_dir)).root
        outcomes = extract(csv_files, arguments.column, arguments.separator,
                           workers, arguments.out, staging_root)

    failed = [outcome for outcome in outcomes if not outcome["ok"]]
    written = sum(outcome["distinct"] for outcome in outcomes)
    print(f"\n  {len(outcomes) - len(failed):,} of {len(outcomes):,} file(s) read")
    for outcome in failed:
        print(f"  could not read {outcome['file'].name}: {outcome['problem']}")
    for outcome in outcomes:
        if outcome.get("staging_problem"):
            print(f"  could not copy {outcome['file'].name} locally, read it "
                  f"in place ({outcome['staging_problem']})")
    print(f"\nWrote {written:,} value(s) to {arguments.out}, "
          "with repeats across files; dedupe_values.py removes them")


if __name__ == "__main__":
    main()
