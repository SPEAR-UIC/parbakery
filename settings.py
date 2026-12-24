"""parbake_v2/settings.py - tunable constants

Every module imports this first, so it holds the Python version check.

Authors: Melanie Cornelius
"""

import sys

# Here so the message comes before anything fails confusingly.
if sys.version_info < (3, 10):
    raise SystemExit(
        "parbake needs Python 3.10 or newer; this is "
        f"{sys.version_info.major}.{sys.version_info.minor}.\n"
        "On a cluster there is usually a newer one: try\n"
        "    module avail python\n"
        "and load one, or run it directly: /path/to/python3.11 parbakery.py ..."
    )


# Recorded in every output (CORE-14); match pyproject.toml.
PROGRAM_NAME = "parbake_v2"
PROGRAM_VERSION = "2.0.0b3"
GENERATED_BY = f"{PROGRAM_NAME} {PROGRAM_VERSION}"

# The card format every card is written in; any format a plugin claims is read.
CARD_FORMAT = "croissant"


# What pandas decompresses from the name. Not zip: picking an archive member is a judgement.
COMPRESSION_SUFFIXES = (".gz", ".bz2", ".xz")

# Longest first, so ".csv.gz" wins over ".csv".
CSV_SUFFIXES = tuple(sorted((".csv",) + tuple(f".csv{c}" for c in COMPRESSION_SUFFIXES),
                            key=len, reverse=True))

# Keep the text exactly as written: "NA" stays a word, a blank line is a row.
LITERAL_READ_SETTINGS = {
    "dtype": str,
    "keep_default_na": False,
    "na_filter": False,
    "skip_blank_lines": False,
}


# Cells, not rows: memory is rows times columns.
CELL_BUDGET_PER_BATCH = 1_000_000
MINIMUM_BATCH_ROWS = 2_000
MAXIMUM_BATCH_ROWS = 100_000

DEFAULT_PREVIEW_ROWS = 1000

# Files up to this size are counted exactly rather than sampled.
EXACT_ROW_COUNT_LIMIT = 8 << 20


# Counted apart from blanks, compared without case.
NULL_LIKE_TEXT = frozenset({"na", "n/a", "null", "nan", "none"})

# Compared without case. 0 and 1 count as numbers, not here.
TRUE_FALSE_TEXT = frozenset({"true", "false", "t", "f", "yes", "no", "y", "n"})

# Distinct values tracked per column. Past it the distinct count is a floor.
DEFAULT_VALUES_TRACKED = 1000

# Share of all rows, blanks included, one value must cover for a constant column.
# Below 1.0 to allow a few stray rows.
SINGLE_VALUE_THRESHOLD = 0.99


DEFAULT_VALUES_SHOWN = 10

# A value list covering less than this share of rows is not printed.
MINIMUM_LISTING_COVERAGE = 0.10


# Matched against whole name parts. Not "name": MACHINE_NAME is not a person.
COLUMN_NAMES_TO_WATCH = frozenset({
    "user", "username", "login", "uid", "owner", "submitter",
    "email", "mail", "project", "account", "person",
})

# Values peeked at per batch when asking whether a column holds paths.
PATH_PROBE_VALUES = 1000


# As in USERNAME_GENID: an anonymised stand-in.
ANONYMISED_NAME_PART = "genid"

# A likely decoding table: at most this many values, each in this many rows.
ENUMERATION_MAX_VALUES = 50
ENUMERATION_ROWS_PER_VALUE = 10
# Names that say "code" allow more: Polaris EXIT_STATUS has 101 values in a year.
CODED_NAME_PARTS = frozenset({"code", "status", "state", "type", "category", "severity",
                              "priority"})
CODED_MAX_VALUES = 256

# Common "no value" numbers; hinted when one is a column's extreme.
SENTINEL_NUMBERS = frozenset({-1, -9, -99, -999, -9999, 9999, 99999, 999999})


CHECKPOINT_EVERY_ROWS = 1_000_000
CHECKPOINT_DIRECTORY_NAME = ".parbake_checkpoints"


DEFAULT_WORKER_LIMIT = 8
POLL_SECONDS = 0.05
STAGING_PREFIX = "parbake_staging_"


DEFAULT_OUTPUT_DIRECTORY = "parbake_output"


# Per batch-group subprocess: AIDRIN's own docs call the heavy governance
# metrics slow; a hung metric should cost one group's results, not the run.
ENRICH_TIMEOUT_SECONDS = 600
# For the --version probe alone. aidrin answers in a second or is not there.
VERSION_TIMEOUT_SECONDS = 60
DEFAULT_AIDRIN_COMMAND = "aidrin"
