#!/usr/bin/env python3
"""Settings for reading and describing CSV files.

Everything here is meant to be changed; every other module imports from this one
rather than keeping its own copy. Where a value was chosen by measurement,
NOTES.md has the story behind it.
"""

import sys

# Checked here because every other module imports this one, so the message
# arrives before anything else can fail confusingly. See NOTES.md for why 3.8.
if sys.version_info < (3, 8):
    raise SystemExit(
        "parbake needs Python 3.8 or newer; this is "
        f"{sys.version_info.major}.{sys.version_info.minor}.\n"
        "On a cluster there is usually a newer one available -- try\n"
        "    module avail python\n"
        "and load one, or point at it directly: /path/to/python3.11 parbakery.py ..."
    )


# --- which files we read --------------------------------------------------

# Compression pandas can decompress itself, given the filename. zip is left out:
# an archive can hold several files, and choosing one is a judgement, not a lookup.
COMPRESSION_SUFFIXES = (".gz", ".bz2", ".xz")

# Everything treated as a CSV, longest first so ".csv.gz" wins over ".csv".
CSV_SUFFIXES = tuple(
    sorted((".csv",) + tuple(f".csv{c}" for c in COMPRESSION_SUFFIXES),
           key=len, reverse=True)
)

# How pandas is told to read. All four keep the text exactly as written.
LITERAL_READ_SETTINGS = {
    "dtype": str,               # never convert anything on the way in
    "keep_default_na": False,   # "NA" stays the word "NA"
    "na_filter": False,         # ...and so do "NULL", "None", "NaN"
    "skip_blank_lines": False,  # an empty line is a row, not nothing
}


# --- how much to read at a time -------------------------------------------

# Batch size in CELLS rather than rows, because memory is rows times columns
# (measurements in NOTES.md).
CELL_BUDGET_PER_BATCH = 1_000_000

# Bounds on the row count that budget works out to; both ends measured, see
# NOTES.md.
MINIMUM_BATCH_ROWS = 2_000
MAXIMUM_BATCH_ROWS = 100_000

# Rows read by --preview when no number is given.
DEFAULT_PREVIEW_ROWS = 1000

# Files at or below this size have their rows counted exactly rather than
# estimated -- reading 8 MB to count newlines is cheaper than sampling it.
EXACT_ROW_COUNT_LIMIT = 8 << 20


# --- what gets measured ---------------------------------------------------

# Text that usually means "no value" but is stored as letters. Counted
# separately from genuinely empty fields, so you can see which you have.
# Compared without regard to case.
NULL_LIKE_TEXT = frozenset({"na", "n/a", "null", "nan", "none"})

# Different values counted per column. Past this, new values stop being tracked,
# which keeps memory flat on a column where every value differs. The distinct
# count then becomes a floor, and says so.
DEFAULT_VALUES_TRACKED = 1000

# A column "holds one value" when one value covers at least this share of ALL
# its rows -- blanks included, so a half-empty column does not qualify. The 1%
# margin catches a constant column with a handful of stray rows in it.
SINGLE_VALUE_THRESHOLD = 0.99


# --- what gets shown ------------------------------------------------------

# Values listed per column in the report.
DEFAULT_VALUES_SHOWN = 10

# A list of values is only worth printing when the values repeat. Below this
# share of the rows the list describes nothing, so one summary line is printed
# instead. Measured on real files; see NOTES.md.
MINIMUM_LISTING_COVERAGE = 0.10


# --- looking for data that has not been anonymised ------------------------

# Column names that often hold something identifying. Matching is
# case-insensitive and looks for the word anywhere in the name, so "username"
# matches "USERNAME_GENID" and "submitting_username" alike.
#
# THIS LIST NEEDS WORK -- the bare word "name" flags MACHINE_NAME and
# QUEUE_NAME, which are not identities.
COLUMN_NAMES_TO_WATCH = (
    "user", "username", "login", "uid", "owner", "submitter",
    "email", "mail", "name", "project", "account", "person",
)

# Values looked at when asking "does this column hold paths?". Asked of every
# column of every batch, so it is deliberately a peek rather than a scan.
PATH_PROBE_VALUES = 1000


# --- carrying on after a run is killed ------------------------------------

# Rows between checkpoints. No size threshold is needed: a file smaller than
# this never reaches one.
CHECKPOINT_EVERY_ROWS = 1_000_000

# Checkpoints live in their own directory inside the output, so the whole lot
# can be removed when a run finishes. A leading dot keeps them out of the way.
CHECKPOINT_DIRECTORY_NAME = ".parbake_checkpoints"


# --- running in parallel ---------------------------------------------------

# Workers when --workers is not given, before capping by CPU and file count.
DEFAULT_WORKER_LIMIT = 8

# How often the parent checks on workers and redraws.
POLL_SECONDS = 0.05


# --- copying files to local disk before reading them ----------------------

# Prefix for the temporary directory each run copies into. Why copying exists at
# all, and why it is off by default, is explained where it happens: parbakery.py.
STAGING_PREFIX = "parbake_staging_"


# --- where the output goes ------------------------------------------------

# Output is sorted by kind, one subdirectory each, so a directory of fifty
# datasets does not become a heap of a hundred and fifty files. Everything here
# is par-baked -- unreviewed and machine-generated -- and the names say so.
#
# DIRECTORY_DOCUMENTATION.txt stays at the top level: it is the index to all
# three, and filing it under one of them would be odd.
DEFAULT_OUTPUT_DIRECTORY = "parbake_output"
INDEX_FILENAME = "DIRECTORY_DOCUMENTATION.txt"

CROISSANT_SUBDIRECTORY = "parbaked_croissants"     # .parbaked.json
MARKDOWN_SUBDIRECTORY = "parbaked_markdown"        # .parbaked.md
TEXT_SUBDIRECTORY = "parbaked_txt"                 # .txt, the readable reports

OUTPUT_SUBDIRECTORIES = (
    CROISSANT_SUBDIRECTORY, MARKDOWN_SUBDIRECTORY, TEXT_SUBDIRECTORY,
)
