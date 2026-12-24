# parbake_v2

Drafts foundation data cards from directories of HPC data files.

A collection is one directory of files sharing a schema. `parbakery.py scan`
measures a collection and writes its collection foundation data card draft
(CFDC, `NAME.par.cfdc.json`). The draft holds names, measurements and
suggestions; every judgement is left to bakery_v2, which finishes the card.
`parbakery.py dataset` measures one file against a finished CFDC and writes its
dataset card draft (DFDC).

Design, decisions and status: [PLAN.md](PLAN.md). Card format, mapped to the
acceptance criteria: [FORMAT.md](FORMAT.md). Criteria: [criteria/](criteria/).

Cards are built as a format-free card model (`cardformat/model.py`) and written
by a card format plugin (`cardformat/croissant.py`, Croissant 1.1 JSON-LD), the
one `settings.CARD_FORMAT` names. Only the plugin knows a format's terms; a new
format is a new plugin. `card_markdown.py` renders any card as Markdown.

## Install

Python 3.10 or newer; pandas 2.0 or newer (for `to_datetime(format="ISO8601")`);
rdflib 6.0 or newer. The list is in `pyproject.toml`.

```
pip install numpy pandas psutil rdflib pytest
pip install mlcroissant        # optional
```

`psutil` drives the progress display. `rdflib` expands a Croissant card's
terms (CORE-01). `mlcroissant`, when installed, cross-checks Croissant cards;
its result is advisory. `pytest` runs the tests.

## Scan a collection

```
python3 parbakery.py scan DIR --machine POLARIS
```

Reads the first 1,000 rows of every CSV directly inside `DIR` (`.gz`, `.bz2`
and `.xz` included) and writes to `./parbake_output/POLARIS_<dir name>/`.
Subdirectories are listed, not entered.

| option | effect |
|---|---|
| `--machine NAME` | the machine the data came from; prefixes the collection name. Letters, digits, `_` and `-` only |
| `--out DIR` | output goes under `DIR/NAME/` (default `./parbake_output`) |
| `--preview [N]` | read the first N rows of each file (default 1,000) |
| `--full` | read every row; overrides `--preview` |
| `--workers N` | files read at once, one process each (default up to 8, capped by CPUs and files) |
| `--separator C` | field separator (default `,`) |
| `--batch-size N` | rows read at a time per worker (default from file width) |
| `--values-tracked N` | distinct values counted per column before the count becomes a floor (default 1,000) |
| `--values-shown N` | common values kept per column (default 256) |
| `--no-identifier-check` | skip the un-anonymised data check |
| `--no-checkpoints` | save no progress within a file |
| `--checkpoint-every N` | rows between progress saves (default 1,000,000) |
| `--checkpoint-dir DIR` | where progress is saved (default `<out>/<NAME>/.parbake_checkpoints`) |
| `--rescan` | read every file again |
| `--batch-local-copies` | each worker copies its file to local disk and reads the copy (Lustre) |
| `--local-copy-dir DIR` | where the copies go (default `$TMPDIR`) |

Flags can be kept in a file, one or more per line, `#` for comments, and read
with `@FILE`; later flags win:

```
python3 parbakery.py @polaris_djc.args --workers 4
```

## Output

```
<out>/<NAME>/
  NAME.par.cfdc.json      the CFDC draft
  NAME.par.cfdc.md        the draft rendered, with the scan and the suggestions
  scan.json               every file in the directory and its outcome
  collection.json         shared columns, differing files, combined measurements, suggestions
  work/<file>.measured.json, work/<file>.txt
  .parbake_checkpoints/   progress; removed after a scan with no failures
```

- The collection's columns are those most files share. Other files are named
  with their missing or extra columns and left out of the combined
  measurements; the directory is not split.
- The draft carries the par-baked markers, proposes the collection's files
  (format and file pattern), and fails validation on purpose.
- Suggestions (data types, sensitive names, decoding tables, sentinel values,
  empty and constant columns) each name the rule that made them. The rules are
  in `suggestions.py`.

## Reruns, kills and Lustre

- A rerun reads a file again only when its size, modification time or a
  measuring setting changed. `--rescan` forces it.
- Each `.measured.json` is written last and atomically, so a killed scan never
  leaves a partial result. Files read part-way resume from their checkpoint.
- With `--batch-local-copies`, staging directories left by a killed run are
  reported at the next run, never deleted.

## Measure one dataset against its collection card

```
python3 parbakery.py dataset FILE --card NAME.cfdc.json [--out DIR] [--aidrin CMD | --no-aidrin]
```

AIDRIN lives in its own environment (it brings Flask, Celery and a newer
Python); parbake only calls its command. This project's is
`../.venv-aidrin/bin/aidrin`, AIDRIN 2026.10.1. AIDRIN reads no compressed
files, so a compressed dataset is decompressed into the work folder for it,
needing that much free disk while it runs.

Refuses anything but a finished CFDC. Reads FILE in full with the identifier
check, hashes its stored bytes, records mismatches against the card, runs AIDRIN
with the card's roles, and writes `<out>/<STEM>/STEM.par.dfdc.json` and `.md`:
the card's content unchanged, plus the file, its statistics, time span,
identifier check, mismatches and readiness. Staging and checkpoints work as in a
scan. An `--aidrin` command that cannot be found stops the run before the read;
if every AIDRIN metric fails, a warning says why.

## Measure one file

```
python3 describe_csv.py FILE [--preview [N]] [--json OUT]
python3 card_markdown.py CARD [OUT.md]
```

## Skills

`skills/` holds agent skills for reading FDCs.

| skill | reads |
|---|---|
| `using-collection-fdcs` | a Collection FDC |
| `using-collection-and-dataset-fdcs` | a Dataset FDC and its Collection FDC |
| `using-fdcs-small-models` | either, in short form for small models |

## Tests

```
python3 -m pytest
```

## Known limits

- A column with more distinct values than `--values-tracked` stops counting new
  values. Its common-value list is then the commonest among those first seen,
  and depends on `--batch-size`. See PLAN.md, "v1 bugs found while porting".
- A file counts as unchanged when its size and modification time match. On a
  filesystem that keeps whole seconds only, a same-size rewrite within one
  second is not seen; `--rescan` reads everything again.
- Dates are ISO 8601 values containing `-`. Compact dates (`20240502`) count as
  whole numbers; times on their own are not detected.
