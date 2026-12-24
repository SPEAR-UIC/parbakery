#!/usr/bin/env python3
"""parbake_v2/parbakery.py - draft foundation data cards from HPC data files

    python3 parbakery.py scan DIR [--machine NAME] [--out DIR] [--full | --preview N]
    python3 parbakery.py dataset FILE --card NAME.cfdc.json [--out DIR]
scan: measure one collection directory, toward its CFDC draft.
dataset: read one file in full against its finished CFDC, toward its DFDC draft.
Flags can be kept in a file and read with @FILE.

Authors: Melanie Cornelius
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

from arguments import add_separator, add_staging, add_workers, directory, make_parser
from dataset import NotAFinishedCard, measure_dataset
from readiness import AidrinNotFound
from scan import is_machine_name, scan_directory
from settings import (
    CHECKPOINT_DIRECTORY_NAME,
    CHECKPOINT_EVERY_ROWS,
    CODED_MAX_VALUES,
    DEFAULT_AIDRIN_COMMAND,
    DEFAULT_OUTPUT_DIRECTORY,
    DEFAULT_PREVIEW_ROWS,
    DEFAULT_VALUES_TRACKED,
)


def machine_name(text):
    """argparse type: return a machine name safe in a file name."""
    if not is_machine_name(text):
        raise argparse.ArgumentTypeError(
            f"not a machine name: {text!r}; use letters, digits, _ and - only")
    return text


def add_scan_command(commands):
    """Add the scan subcommand and its flags."""
    scan = commands.add_parser(
        "scan", help="measure one collection directory, toward its CFDC draft",
        description="Measure every CSV directly inside DIRECTORY, one collection.")
    scan.add_argument("directory", type=directory, help="the collection's directory")
    scan.add_argument("--machine", type=machine_name, default=None, metavar="NAME",
                      help="the machine the data came from; prefixes the collection name")
    scan.add_argument("--out", default=DEFAULT_OUTPUT_DIRECTORY, metavar="DIR",
                      help=f"where output goes, under DIR/NAME/ (default: ./{DEFAULT_OUTPUT_DIRECTORY})")
    scan.add_argument("--preview", nargs="?", type=int, const=DEFAULT_PREVIEW_ROWS,
                      default=DEFAULT_PREVIEW_ROWS, metavar="N",
                      help=f"read the first N rows of each file (default {DEFAULT_PREVIEW_ROWS})")
    scan.add_argument("--full", action="store_true", help="read every row of every file")
    add_workers(scan)
    add_separator(scan)
    scan.add_argument("--batch-size", type=int, default=None, metavar="N",
                      help="rows read at a time per worker (default: from file width); "
                           "lower it if runs are killed")
    scan.add_argument("--values-tracked", type=int, default=DEFAULT_VALUES_TRACKED, metavar="N",
                      help=f"distinct values counted per column (default {DEFAULT_VALUES_TRACKED:,})")
    # Holds a whole decoding table, for the enumeration hint.
    scan.add_argument("--values-shown", type=int, default=CODED_MAX_VALUES, metavar="N",
                      help=f"common values kept per column (default {CODED_MAX_VALUES})")
    scan.add_argument("--no-identifier-check", action="store_true",
                      help="skip the un-anonymised data check")
    scan.add_argument("--no-checkpoints", action="store_true",
                      help="do not save progress within a file; a killed read starts that file over")
    scan.add_argument("--checkpoint-every", type=int, default=CHECKPOINT_EVERY_ROWS, metavar="N",
                      help=f"rows between progress saves (default {CHECKPOINT_EVERY_ROWS:,})")
    scan.add_argument("--checkpoint-dir", default=None, metavar="DIR",
                      help=f"where progress is saved (default: <out>/<NAME>/{CHECKPOINT_DIRECTORY_NAME})")
    scan.add_argument("--rescan", action="store_true",
                      help="read every file again, even those unchanged since the last scan")
    add_staging(scan)
    scan.set_defaults(run=run_scan)


def run_scan(arguments):
    """Run the scan subcommand."""
    settings = {
        "separator": arguments.separator,
        "preview_rows": None if arguments.full else arguments.preview,
        "batch_size": arguments.batch_size,
        "values_tracked": arguments.values_tracked,
        "values_shown": arguments.values_shown,
        "skip_identifier_check": arguments.no_identifier_check,
    }
    scan_directory(arguments.directory, Path(arguments.out), settings,
                   machine=arguments.machine,
                   workers=arguments.workers,
                   checkpoints=not arguments.no_checkpoints,
                   checkpoint_every=arguments.checkpoint_every,
                   checkpoint_directory=arguments.checkpoint_dir,
                   stage_locally=arguments.batch_local_copies,
                   staging_parent=arguments.local_copy_dir,
                   rescan=arguments.rescan)


def add_dataset_command(commands):
    """Add the dataset subcommand and its flags."""
    dataset = commands.add_parser(
        "dataset", help="read one file in full against its finished CFDC",
        description="Read FILE in full, with checksum and identifier check, against its CFDC.")
    dataset.add_argument("file", type=Path, help="the dataset file")
    dataset.add_argument("--card", type=Path, required=True, metavar="CFDC",
                         help="the collection's finished card, NAME.cfdc.json")
    dataset.add_argument("--out", default=DEFAULT_OUTPUT_DIRECTORY, metavar="DIR",
                         help=f"where output goes, under DIR/STEM/ (default: ./{DEFAULT_OUTPUT_DIRECTORY})")
    add_separator(dataset)
    dataset.add_argument("--batch-size", type=int, default=None, metavar="N",
                         help="rows read at a time (default: from file width)")
    dataset.add_argument("--values-tracked", type=int, default=DEFAULT_VALUES_TRACKED, metavar="N",
                         help=f"distinct values counted per column (default {DEFAULT_VALUES_TRACKED:,})")
    dataset.add_argument("--checkpoint-every", type=int, default=CHECKPOINT_EVERY_ROWS, metavar="N",
                         help=f"rows between progress saves (default {CHECKPOINT_EVERY_ROWS:,})")
    dataset.add_argument("--aidrin", default=DEFAULT_AIDRIN_COMMAND, metavar="CMD",
                         help=f"the aidrin command (default: {DEFAULT_AIDRIN_COMMAND})")
    dataset.add_argument("--no-aidrin", action="store_true",
                         help="skip the readiness metrics; the card then fails AIR-01 to AIR-03")
    add_staging(dataset)
    dataset.set_defaults(run=run_dataset)


def run_dataset(arguments):
    """Run the dataset subcommand."""
    if not arguments.file.is_file():
        raise SystemExit(f"not a file: {arguments.file}")
    try:
        record = measure_dataset(arguments.file, arguments.card, Path(arguments.out),
                                 separator=arguments.separator, batch_size=arguments.batch_size,
                                 values_tracked=arguments.values_tracked,
                                 checkpoint_every=arguments.checkpoint_every,
                                 stage_locally=arguments.batch_local_copies,
                                 staging_parent=arguments.local_copy_dir,
                                 aidrin=None if arguments.no_aidrin else arguments.aidrin)
    except (NotAFinishedCard, AidrinNotFound) as problem:
        raise SystemExit(str(problem))
    outcome = record["outcome"]
    print(f"{record['file']['name']}: " + (f"{outcome['rows_read']:,} rows read"
                                           if outcome["ok"] else outcome["problem"]))
    print_readiness(record.get("readiness"))


def print_readiness(metrics):
    """Print how many readiness metrics computed, and warn if none did."""
    if not metrics:
        return
    statuses = Counter(each.status for each in metrics)
    print(f"readiness: {statuses['computed']} computed, {statuses['failed']} failed, "
          f"{statuses['not applicable']} not applicable")
    if statuses["failed"] and not statuses["computed"]:
        first = next(each for each in metrics if each.status == "failed")
        print(f"warning: every AIDRIN metric failed, the first with: {first.reason}", file=sys.stderr)


def make_command_line():
    """Return the parser with every subcommand."""
    parser = make_parser(__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    add_scan_command(commands)
    add_dataset_command(commands)
    return parser


def main(argv=None):
    """Parse the command line and run the chosen subcommand."""
    arguments = make_command_line().parse_args(argv)
    arguments.run(arguments)


if __name__ == "__main__":
    main()
