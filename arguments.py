"""Command-line flags shared by parbakery.py and the tools beside it."""

import argparse
import shlex
from pathlib import Path

from settings import DEFAULT_WORKER_LIMIT


def read_argument_file_line(line):
    """Split an @ file line as a shell would: "--out reports/" is two words,
    quotes keep spaces, and # starts a comment."""
    return shlex.split(line, comments=True)


def make_parser(description):
    """A parser that also reads flags from @files; later flags win."""
    parser = argparse.ArgumentParser(description=description, fromfile_prefix_chars="@")
    parser.convert_arg_line_to_args = read_argument_file_line
    return parser


def directory(text):
    """argparse type: an existing directory, resolved."""
    path = Path(text).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"not a directory: {path}")
    return path


def add_separator(parser):
    parser.add_argument("--separator", default=",", help="field separator (default: ,)")


def add_workers(parser):
    parser.add_argument(
        "--workers", type=int, default=None, metavar="N",
        help=f"files read at once, one process each (default: up to "
             f"{DEFAULT_WORKER_LIMIT}, capped by CPU count and file count)")


def add_staging(parser):
    parser.add_argument(
        "--batch-local-copies", action="store_true",
        help="each worker copies its file to local disk and reads it there; for "
             "Lustre and similar, where opening a file is slow")
    parser.add_argument(
        "--local-copy-dir", metavar="DIR", default=None,
        help="where --batch-local-copies puts the copies (default: $TMPDIR)")
