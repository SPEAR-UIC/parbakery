# v2 plan: collection and dataset foundation data cards

Working plan for parbake_v2 and bakery_v2. Read this before changing either.
Update it at the end of every step, in the same commit as the step.

The card format is in [FORMAT.md](FORMAT.md).

## Terms

| term | meaning |
|---|---|
| collection | one directory of CSV files sharing one column schema; one machine by default |
| dataset | one file in a collection |
| CFDC | collection foundation data card; one per collection, posted 1:1 with it |
| DFDC | dataset foundation data card; one path, one collection, posted 1:1 with the dataset |
| draft | a card parbake wrote; par-baked, fails validation on purpose |
| finished | a card the bakery wrote after a person answered everything |

## Flow

```
1. parbake_v2 scan DIR        -> NAME.par.cfdc.json        (1000-row preview per file)
2. bakery_v2                  -> NAME.cfdc.json            (person: meanings, roles, guidance)
3. NAME.cfdc.json copied next to the data
4. parbake_v2 dataset FILE --card NAME.cfdc.json
                              -> FILE.par.dfdc.json        (full read, AIDRIN with the card's roles)
5. bakery_v2                  -> FILE.dfdc.json            (person: scores read against guidance)
```

Rules the tools enforce:

- Nothing is released without a finished CFDC. A CFDC is a deliverable on its own.
- DFDCs are optional; only important datasets get one.
- Step 4 refuses a draft card. A file whose columns do not match the card is
  flagged as a mismatch and sent to review, not refused.
- A DFDC whose CFDC was baked again since is reported stale.

## Decisions

| date | decision |
|---|---|
| 2026-11-10 | Two card levels, CFDC and DFDC, as in Terms. |
| 2026-11-10 | A collection is always a directory. One directory, one CFDC. |
| 2026-11-10 | Exactly one path per DFDC; each DFDC belongs to exactly one CFDC. |
| 2026-11-10 | One collection per machine by default, not required. Later: copy one CFDC's answers onto another machine's CFDC (POLARIS power log onto AURORA power log). |
| 2026-11-10 | Readiness guidance is prose plus threshold, per AIDRIN metric. Prose required; threshold optional and may be "not set" for years. |
| 2026-11-10 | Scan reads the first 1000 rows of each file by default. Full reads happen per dataset in step 4. |
| 2026-11-10 | `--machine NAME` is optional on a scan; without it the bakery asks. |
| 2026-11-10 | Scan keeps fault tolerance: checkpoints, resume after a kill, Lustre copy-to-local. Per-file measurements go to a working folder, not out as cards. |
| 2026-11-10 | Build in new directories, parbake_v2 and bakery_v2. v1 stays untouched and runnable until v2 produces a CFDC and a DFDC end to end. |
| 2026-11-10 | Kept v1 modules are copied unchanged with their tests and committed before any edit, so every change is a diff against known-good code. |
| 2026-11-10 | Commits credit only Melanie Cornelius; no co-author trailers. File headers: `Authors: Melanie Cornelius`. One commit per finished step. |
| 2026-11-10 | parbake is where correctness matters most; bakery_v2 may be reworked heavily, its complexity is the interface. |
| 2026-11-10 | Cards follow the drafted acceptance criteria (`drafted_doc/`), working copy in `criteria/`. FORMAT.md maps every criterion to a key. |
| 2026-11-10 | Card ids are assigned and held in the bakery database, with urls, versions, dates, sign-offs and change logs. Cards are written from it. |
| 2026-11-10 | A finished CFDC has no files, checksums, statistics or readiness metrics; scan evidence stays in the draft and the database. |
| 2026-11-10 | parbake_v2 copies the CFDC's meaning content into each DFDC and flags mismatches (REL-02, REL-03, REL-06); it does not refuse a mismatched file. |
| 2026-11-10 | Every collection gets a CFDC. DFDCs are optional, one per selected file. |
| 2026-11-10 | Human review: every CFDC; at least one DFDC per collection; any DFDC with a mismatch. Other DFDCs pass on validators alone (new VAL-07). |
| 2026-11-10 | A dataset is one file. CSV now; Parquet and HDF5 later, so file reading stays behind one boundary. |
| 2026-11-10 | parbake may suggest deterministic things (types, sensitive names, likely enumerations, sentinels), each naming the rule that made it; never written into a card field. |
| 2026-11-10 | Readiness guidance and thresholds become AIR-04 (CFDC, SHOULD); threshold results in each DFDC become AIR-05 (SHOULD). |
| 2026-11-10 | One directory per scan run. Output goes to `<out>/<NAME>/`, so several scans can share one `--out`. |
| 2026-11-10 | A scan re-reads a file only when its size, mtime or a measuring setting changed; `--rescan` forces. Replaces v1 `--skip-existing`, which trusted any existing output. |
| 2026-11-10 | A collection's columns are the list most of its files share (ties: first file), not the first file's. |
| 2026-11-10 | Combined measurements are exact or marked: distinct counts flag a floor, a column holds one value only if every file holds that same value. |
| 2026-11-10 | v1 measuring code may change. Type evidence uses pandas: `to_numeric` for whole numbers, `to_datetime(format="ISO8601")` for dates. Use packages, not hand-written parsers; kernel style; keep it simple. |
| 2026-11-10 | Suggestion rules as in `suggestions.py`. `name` alone does not suggest a role. A scan keeps 50 common values per column, so decoding tables up to 50 codes are seen whole. |
| 2026-11-10 | Old documentation and formats (`complete_documentation/` and others) removed as defunct. Card content is designed from the criteria and FORMAT.md. |
| 2026-11-10 | Decoding-table hint also fires for up to 256 values when the column name says it is coded (`code`, `status`, ...); scans keep 256 values per column. Measurements alone cannot tell codes (EXIT_STATUS, 101 values a year) from counts (CORES_USED). |
| 2026-11-10 | bakery_v2 starts empty: nothing is carried over from v1's databases. |
| 2026-11-10 | No machine hardware (v1 iterations, partitions) in v2. |
| 2026-11-10 | Card id: permanent, separate from the display name, typed by the expert at first bake, e.g. `POLARIS/DJC`. |
| 2026-11-10 | Sign-off is a typed name and today's date. |
| 2026-11-10 | A re-import whose columns differ from its collection's is refused, not merged. |
| 2026-11-10 | A rejected suggestion is dismissed with a reason, so "where applicable" criteria (FLD-04, FLD-05) record "not applicable". |
| 2026-11-10 | A sign-off counts only for the revision it saw; every change raises the revision. |
| 2026-11-10 | Baking an unfinished card writes `NAME.par.cfdc.json` with the markers and its outstanding list; only a card with nothing outstanding becomes `<card id>.cfdc.json`. |
| 2026-11-10 | First finished bake is 1.0.0; later bakes raise the minor number by default (`--bump`) and only when the content hash changed; a new version needs a change summary. Dates: created at first bake, published at first finished bake, modified at each new version. |
| 2026-11-10 | A copied description is marked `copied` and is a VAL-03 gap until a person saves it unchanged (`approved`) or changes it (`edited`). |
| 2026-11-10 | DFDC defaults as in the D-step plan: full read always; checksum of the stored bytes; common values published only when exact; mismatches flagged, not refused. |
| 2026-11-10 | DFDC review per VAL-07 as in step E2; DFDC version 1.0.0 raised MAJOR on a changed file checksum; sdVersion raised on card-only changes. |
| 2026-11-10 | Every bakery_v2 table change raises SCHEMA_VERSION (now 2, after the B2, B3 and E1 changes went in at 1 and a stale database failed mid-query); Alembic once a database worth migrating exists. |
| 2026-11-10 | SCHEMA_VERSION 3 adds `fields.anonymization_method`; version 2 databases are upgraded in place by a plain ALTER (`UPGRADES`), since a database with real answers now exists. Alembic if upgrades grow beyond added columns. |
| 2026-11-10 | `fdc:anonymization` is `{"status", "method"}`: status one of `not identifying`, `anonymized`, `pseudonymized`, `identifying`; method required for anonymized and pseudonymized. Chosen from a list, never free text; unset means not assessed. |
| 2026-11-10 | `fdc:recommendedImprovements`, on the collection (a list) and on each field (prose): changes the data team could make. Published in the card; never blocks baking. A view listing them all comes later. SCHEMA_VERSION 4 adds `fields.improvements`. |
| 2026-11-11 | Collection field defaults (unit, timestamp format, timezone, time resolution, anonymization): a field left empty inherits them; a field's own answer overrides for that field only and never changes the default. A status and its detail (resolution and interval, anonymization and method) are inherited or overridden together. Unit starts `unitless`, anonymization not assessed. SCHEMA_VERSION 5. |
| 2026-11-11 | FLD-03: `fdc:timeFormat` is `{format, timezone, resolution}`, each required; resolution `event-driven` or `fixed interval` with `intervalSeconds`. |
| 2026-11-10 | bakery_v2 uses SQLite for the foreseeable future; MySQL and PostgreSQL stay possible by URL but are not tested. |
| 2026-11-10 | The Hugging Face validator is skipped (VAL-01 is met by mlcroissant alone for now). |
| 2026-11-12 | VAL-01 is general: the validator set designated for Dataset FDCs, which includes mlcroissant; the lab adds its own. |
| 2026-11-10 | Licence choice pending the lab's check. |
| 2026-11-10 | AIDRIN 2026.10.1 is installed in `.venv-aidrin/` (project root, outside both repos) and called with `--aidrin`. It reads no compressed files, so the dataset step decompresses into its work folder for it. A threshold compares one headline number per metric, by a fixed rule; per-column results take the worst column. |
| 2026-11-10 | Validators are part of this work, built later from `criteria/fdc_acceptance_criteria.csv`. |
| 2026-11-10 | The DOI in `citeAs` is a MAY (new CORE-14); CORE-09 keeps BibTeX and the card version as MUST. |
| 2026-11-10 | Any CFDC change requires at least one DFDC generated from the new version to be reviewed again (VAL-07). |
| 2026-11-10 | CORE-08 accepts an SPDX licence URL or the stable URL of a licence the releasing institution publishes; the licence itself is the lab's choice, made later. |
| 2026-11-10 | FDC base URL is the report's ALCF page, `https://www.alcf.anl.gov/publications/alcf-dataset-documentation-procedure-and-ai-readiness-procedure-and-usage-study`. Criteria URI `#criteria-1.0`; `fdc:` prefix `#`. |
| 2026-11-21 | Criteria are format-neutral: no Croissant property names or rules in criterion text; Croissant only in examples. |
| 2026-11-21 | DFDC version (VER-02): MAJOR when records or fields are removed or altered, corrections included; MINOR when only added. Replaces MAJOR on any checksum change; bakery change due at the end of the review. |
| 2026-11-21 | Validation criteria per card: a Dataset FDC is reviewed in full and signed off, or references a signed-off one of the same CFDC version (VAL-07). The FDC validator is the means of checking Auto criteria, not a criterion. |
| 2026-11-21 | Three agent skills in `skills/`: Collection FDCs, Collection and Dataset FDCs, and a short form for small models. Written 2026-12-23 from FORMAT.md. v2 is published to the v1 repositories (SPEAR-UIC/parbakery, SPEAR-UIC/bakery). |
| 2026-11-22 | DFDC version is MAJOR.MINOR (VER-01): PATCH had no meaning, since card-only changes raise sdVersion. CFDCs keep MAJOR.MINOR.PATCH. |
| 2026-11-22 | "Drift" renamed "mismatch" everywhere; the card key is `fdc:mismatch`. |
| 2026-11-22 | A CFDC states its files as one FileSet in `distribution`: format, compression, name pattern (STO-01 to STO-03). parbake proposes them; a person confirms. |
| 2026-11-22 | Validation is split into format plugins. The neutral card model and one plugin per card format live in `parbake_v2/cardformat/`, shared by both tools; the FDC checks and data readers in `bakery_v2/validation/`. A plugin reads a card into the model and checks the format's structure (VAL-01); one reader per data format serves VAL-03; the FDC checks read the model only. Our own checks are designated; mlcroissant runs as an optional cross-check, recorded, never blocking. Writers move behind the same plugins next. |
| 2026-11-22 | Two validation results. Internal: no Internal-stage MUST fails; a bake needs it. Publication: every MUST and SHOULD passes and the format's publication rules hold (Croissant: `url`). The criteria CSV's `Stage` column says which; all FED criteria are Publication. A criterion not checked is a publication gap. |
| 2026-11-22 | Writers move behind the format plugins: a plugin reads and writes; parbake and the bakery build the card model and never JSON. One format per run, set once per tool. The database uses the standard's terms, format-neutral where they can be (`integer`, not `sc:Integer`); the card uses Croissant's. Seven steps, done 2026-11-22: output compared on content at each (key order ignored, empty values left out), the differences listed and explained. |
| 2026-11-23 | A second card format under review: Genesis data cards v2.0.0 (xCard), mapped from the card model in [XCARD_MAPPING.md](XCARD_MAPPING.md). A draft, nothing built; seven open decisions, the first being how the two card kinds are told apart in a format with one card type. |
| 2026-12-22 | Amends "bakery_v2 starts empty": `bakery.py legacy` brings v1 answers where they still fit. Collections match by name, fields by column, only into empty answers; descriptions arrive `copied` for review. Units come only for v1 numeric columns, since v1 kept time zones there. License, version, dates and v1 RAI keys with no v2 question are reported, not brought. |
| 2026-12-23 | Personal information (PI), per `bakery_v2/WORKFLOW.md`. ALCF data hold no sensitive values; AIDRIN's sensitive-value metrics are not applicable. Each collection is released internally or publicly, never both (`fdc:audience`). Every field says whether it could point to a person; a replaced value is still PI. Internal releases may carry PI as is. Public ones may not, and each PI field is tested for re-identification: k-anonymity >= 5 and multiple-attribute risk <= 0.2 by default. A metric not computed or outside its threshold needs a typed sign-off, stated on the card. |
| 2026-12-23 | ALCF data hold no HIPAA data: hipaa-compliance is not applicable. The bakery derives numerical, correlation and categorical columns from the field types, and keeps AIDRIN's feature-coverage threshold of 0.5, unless the card author sets them. |
| 2026-12-24 | A dataset card has its collection's landing page unless given its own (FED-11), and its own limitations after the collection's (RAI-05). Each column the identifier scan flagged is an item resolved in words (RAI-03). An access method beginning "not released" (STO-04) makes VAL-03 not applicable; otherwise the validation block records `recordsRead`. A dataset card id uses the baked file's slug. |
| 2026-12-24 | VER-02 in the bakery: it cannot see the data, so a person declares the append. A file changed since the last bake is a review item answered "added only: why" (MINOR) or "changed: why" (MAJOR), keyed to the new checksum; unanswered, it is a VER-02 gap. FLD-09 accepts an http(s) `fdc:codeDocumentation` on a field as well as a decoding table. |
| 2026-12-24 | First beta: parbake_v2 and bakery_v2 2.0.0b1, tagged `v2.0.0b1`. The bakery still imports the shared card model from `../parbake_v2`, so the two repos sit side by side. |
| 2026-12-24 | On a collection card the mlcroissant cross-check drops its errors for fields with no `source` or `value` and notes why: the card describes no file. Its other errors still count; dataset cards are unchanged. |
| 2026-12-24 | The reader skills in `skills/` cover both card levels: draft markers, key shapes, decoding tables, and citing a DFDC through its CFDC (a DFDC has no `citeAs`). Agent skills for making and maintaining cards live in `../.github/skills/`, listed in `../AGENTS.md`. |
| 2026-12-24 | In a card's Markdown the readiness table shows a metric's headline number; a structured value with no headline reads "structured: see the card file" rather than clipped JSON. |
| 2026-12-24 | Second beta, 2.0.0b2, tagged `v2.0.0b2`: the end-to-end run's fixes. An access method beginning "not released" stays the way to mark a file unreleased. |
| 2026-12-24 | A new download base moves each dataset URL made from the old one; a URL typed by hand stays. `bakery download-base` sets it outside the interface. REL-03 stays at codes missing from tables, values outside sentinels and type changes. Throughput is not needed for beta. |
| 2026-12-24 | Federal publication keys (FED-03, FED-04, FED-06, FED-08, FED-09, FED-16): one `funding` `sc:Grant` holds the DOE contract and the program office's name; `fdc:ostiProductType`, `fdc:reportNumber`, `fdc:contact`, `fdc:accessProcedure`. The bakery bakes AC02-06CH11357, ASCR, `DA` and support@alcf.anl.gov unless a person answers otherwise; a dataset card takes its collection's. A report number is checked only where present. Access is restricted when the audience is internal, which needs an access procedure. FED-07 stays unchecked. `bakery validate` checks VER-02 from a dataset card's change log: 1.0 first, a "File changed, added only:" entry raises MINOR, another file change raises MAJOR, any other entry keeps the version, and the card's version is the last. |
| 2026-12-24 | Third beta, 2.0.0b3, tagged `v2.0.0b3`: the download base, the federal keys and the VER-02 check. |

## Steps

Status: `done`, `current`, `next`, or blank.

### parbake_v2: scan to CFDC draft

| step | status | produces |
|---|---|---|
| P0 | done | directories, this plan, FORMAT.md, working criteria |
| P1 | done | measuring core copied unchanged from parbake v1 e65d2b2 with its tests; 176 pass, same as v1 |
| P2 | done | `parbakery.py scan DIR`: `scan.py`, 33 tests; kill and resume checked on real data (below) |
| P3 | done | `collection.py`: columns most files share, differing files named, measurements combined exactly or marked; `collection.json` per scan; 27 tests |
| P4a | done | measuring counts whole numbers, true/false words, ISO 8601 dates and date-times (pandas parsers); v1 measurements unchanged on 1,030 real columns; 23% slower on 20,000-row reads |
| P4 | done | `suggestions.py`: type, role, anonymity, decoding table, sentinel, empty/constant hints, each with its rule; in `collection.json`; 12 tests |
| P5 | done | `cfdc.py`, `cards.py`: each scan writes `NAME.par.cfdc.json` and `.md`; JSON-LD expansion keeps every key (checked with pyld); 5 tests |
| P6 | done | end-to-end scan on real data (`public_data_for_test/`, POLARIS DJC, below); README |

### bakery_v2: CFDC draft to finished CFDC

Draft plan, for review. The bakery's job: hold the record (database), ask a
person what parbake cannot measure, and write cards from the record.

Stack, as v1: Python 3.11, SQLAlchemy 2, Textual; SQLite by default, MySQL or
PostgreSQL by URL. Its own database (`bakery_v2`), never v1's. Imports
parbake_v2's `cards.py`, `cardformat/` and `card_markdown.py` through one link module.

Tables:

| table | holds | criteria |
|---|---|---|
| `machines` | name | |
| `collections` | card id (assigned once, never reused), name, machine, url, version, dates, schema fingerprint, scan evidence (JSON), state | CORE-03..10, VER-01..06 |
| `collection_answers` | one row per dataset-level answer (description, licence, citeAs, creator, publisher, keywords, `rai:*`, derived-work citation), confirmed or not | CORE-04..12, RAI-03, RAI-04 |
| `fields` | per collection column: description, dataType, unit, time format, sentinels, quirks, constant/empty note, anonymization, references, join, description status, decoding table, measurements and suggestions from the scan | FLD-02..11, JOIN-01..02, RAI-01, VAL-03 |
| `enumerations`, `enumeration_values` | decoding tables, per machine (v1 decision) | FLD-04 |
| `aidrin_roles` | the role mapping, one row per collection (JSON) | AIR-02 |
| `readiness_guidance` | per collection and metric: meaning, comparison, value or none | AIR-04 |
| `sign_offs` | card, version, name, date | VAL-04 |
| `card_versions` | card, version, date, change summary, sha256 of the baked file | VER-01, VER-06, REL-05 |

Steps, one per turn, each with tests:

| step | produces |
|---|---|
| B0 done | `bakery_v2/` skeleton: models, database open and version check (from v1 `database.py`), link to parbake_v2 |
| B1 done | import a `.par.cfdc.json`: one collection, its fields, measurements and suggestions. Re-import refreshes the scan evidence, never answers |
| B2 done | answer logic, no screens: record and confirm answers, accept a suggestion (marked `edited` or `approved`), make a decoding table from a suggested value list, roles, guidance, sign-off; `outstanding()` lists every MUST criterion still unmet |
| B3 done | bake: `NAME.cfdc.json` and `.md` per FORMAT.md; id on first bake, version raised when content changes, change log; scan blocks removed; unfinished cards keep the par-baked markers |
| B4 done | screens: collections list; collection questions; one field at a time with its measurements and suggestions (accept with one key); decoding-table editor; roles and guidance; sign-off |
| B5 done | copy answers from another collection (POLARIS power logs onto AURORA power logs) |

Kept from v1 (read before copying): `database.py` (URLs, drivers, version
refusal), decoding-table text parsing from `enumerations.py`, screen patterns.
Dropped: filename parsing and grouping (`importing.py`, `transfer.py`,
file and set screens), `bake_croissants.py`, seeding from documentation.

### parbake_v2: finished CFDC to DFDC draft

`parbakery.py dataset FILE --card NAME.cfdc.json [--out DIR]`: one file, one
DFDC draft, `STEM.par.dfdc.json` and `.md`, under `<out>/<STEM>/`.

| step | status | produces |
|---|---|---|
| D1 | done | read the finished card (a draft card is refused); full read of the file; sha256 and size of its stored bytes; earliest and latest ISO date per column |
| D2 | done | mismatch: columns the card lacks (REL-02), card fields the file lacks (REL-06), meaning flags (REL-03): codes not in the field's decoding table (only when the value list is complete), a dataType the counts contradict |
| D3 | done | AIDRIN with the card's roles, through v1 `enrich.py`'s command-line runner; one readiness entry per metric (AIR-01..03); threshold result from the card's guidance when the metric gives one number (AIR-05) |
| D4 | done | DFDC draft: the card's content copied unchanged, `isPartOf` and `fdc:collectionCard` (REL-01, REL-04), one FileObject (FILE-01, 02), fields with `source` and statistics annotations (FLD-01, FLD-10), time span in the description (CORE-05), identifier check (RAI-02), mismatch, readiness |
| D5 | done | run on `public_data_for_test/` against a CFDC baked from it |

Statistics annotations follow Croissant 1.1 "Representing Descriptive
Statistics": on each field, `annotation` entries with `@id`
`records/<field>/<statistic>`, a `value`, and `equivalentProperty`
`sc:minValue` / `sc:maxValue` for the range; counts use Wikidata Q4049983
(cardinality) as `dataType`. Common values are published only when exact
(the value list holds every distinct value); a column past `--values-tracked`
publishes none, which settles the batch-size limit for published cards.

File format comes from `mimetypes`: `.csv.gz` is `text/csv` with `fdc:compression: gzip`. Whether mlcroissant reads compressed files is for the validation step.
Card fields absent from the file are left out of the DFDC (the mismatch block lists them); new columns get a placeholder field.

D3 is tested with a stand-in `aidrin` script, and the metric table is checked
against `aidrin list` from AIDRIN 2026.10.1, recorded in `tests/aidrin_metrics.json`.

### bakery_v2: DFDC draft to finished DFDC

| step | status | produces |
|---|---|---|
| E1 | done | `dataset_cards` table; `bakery.py import` also reads `.par.dfdc.json`: matched to its collection by CFDC card id; refused if the collection is unknown or the draft was made from another CFDC version (REL-05) |
| E2 | done | review rule (VAL-07): a person signs when a mismatch is flagged or no DFDC of the current CFDC version is signed yet, resolving each mismatch item in words; otherwise the card references the signed one. `outstanding()` for DFDCs: content URL, review or reference, mismatches resolved, AIR-01 and AIR-02 metrics computed or not applicable |
| E3 | done | bake `STEM.dfdc.json`: card id `<CFDC id>/<STEM>`, Croissant 1.1 and criteria, `version` 1.0.0 raised MAJOR when the file's sha256 changes, `sdVersion` raised when only the card changes (VER-03), dates, citeAs, sign-off or reference |
| E4 | done | screens: a collection's dataset cards, mismatch resolution, sign or reference, bake |
| E5 | done | validators: mlcroissant on every DFDC (VAL-01, VAL-05), JSON-LD expansion on every card (VAL-02), the FDC validator for the Auto criteria (VAL-06), versions recorded in the card |

`contentUrl` (FILE-01): per dataset, or a collection's download base plus the
file name. The base is kept in the bakery, not in the CFDC.

### Validators

Step E5 above. The FDC validator (VAL-06) checks every `Auto` criterion for
the card's type, read from `criteria/fdc_acceptance_criteria.csv`.

## Modules from parbake v1 (P1)

Copied byte-identical from v1 commit e65d2b2 (v2 commit 7001a70); the next
commit changed only header paths and Authors lines. v1 tests: 334 pass, 4 skip.

v1 tests not brought across, and where each comes back:

| v1 test | tests | returns at |
|---|---|---|
| `test_parbakery.py` | directory driver, `find_files`, `worker_count` | P2, rewritten against the scan driver |
| `test_already_done.py` | `--skip-existing` and resume from earlier output | P2 |
| `test_staging.py` | `StagingArea`, `staged_copy`, staging through the driver | P2 |
| `test_parbaked_croissant.py` | per-file par-baked card | not returning; P5 writes CFDC tests |
| `test_skill_markers.py`, `test_using_skill_markers.py` | per-file card markers for the skills | P5, if the skills read CFDCs |
| `test_enrich.py` | AIDRIN | DFDC steps |

`croissant_to_md.py` has no tests of its own in v1; P5 adds them for CFDCs.

## v1 bugs found while porting

Fixed in v2; still present in parbake v1.

| found | bug | effect | v2 fix |
|---|---|---|---|
| B1 | the source fingerprint took a file's mtime in whole seconds, so a same-size rewrite within one second looked unchanged | a scan kept stale measurements for such a file | mtime in nanoseconds (scan and checkpoint formats 3); filesystems keeping whole seconds still cannot show it, noted in the README |
| P2 | `describe_csv` keyed checkpoints on the file it read, which under `--batch-local-copies` is a copy at a new temporary path each run | a killed staged run never resumed; every file in progress restarted from row 0 (results were still correct) | checkpoints key on the original (`record_as`); test `test_a_staged_read_resumes_on_the_next_staged_run` |
| P2 | Once a column passes `--values-tracked` distinct values, new values are not counted, so its `most_common_values` are the commonest among the first values seen, not the commonest overall; which values are admitted at the cap depends on batch boundaries, so `--batch-size` changes them. `checkpoints.py` says batch size cannot change a measurement; for these columns it can | for capped columns the common-value list can omit the truly commonest values (seen: a JOBID with 1,823 rows absent); every count, length, range and identifier result is unaffected | not fixed; harmless in a scan (evidence only), must be settled before DFDCs publish statistics (FLD-10) |
| P2 | `distinct_count_is_at_least` in a column's measurements is a flag (counting stopped at the cap), not a number; the v1 collection-card draft and FORMAT.md read it as a count | a combined distinct count built from it would be wrong | fixed at P3: `collection.py` combines both correctly; FORMAT.md section 10 corrected |

| module | why |
|---|---|
| `settings.py` | constants, Python version check |
| `sources.py` | finding and opening files, compressed ones included |
| `measuring.py` | column measurements |
| `checkpoints.py` | resume a killed read |
| `identifiers.py` | un-anonymised data check |
| `staging.py` | Lustre copy-to-local |
| `workers.py` | process pool |
| `progress.py`, `reporting.py` | progress display, text reports |
| `describe_csv.py` | one file's measurement |
| `croissant_to_md.py` | Markdown rendering |
| `arguments.py` | shared flags, `@file` arguments |

Not coming in P1: `parbakery.py` (replaced by the scan driver), `parbaked_croissant.py`
(markers move into the CFDC writer), `previous_run.py` (P2 decides),
`collection_cards.py` (read as reference only), `enrich.py` (DFDC steps),
`parsing_tools/`, `utilities/` (not part of the pipeline).

## Code changes due from the criteria review

Criteria: `criteria/fdc_acceptance_criteria.csv`. Open as of 2026-11-22.

| criterion | change |
|---|---|
| FED-* | FED-07 needs an OSTI dataset-type code list, which OSTI does not publish; FED-12 and FED-18 to FED-21 are not mechanically checkable offline, and no OSTI or DataCite generator exists yet |

Done before beta: CORE-14, STO-01 to STO-03 and VER-03 checks.

Done (2026-11-22): REL-06 check; internal and publication results; CORE-02 check format-neutral (it reads the model).

Done (2026-11-23): VER-04, from the card's own change log: one ascending version
per release, the last of them the card's own. The bake already refuses a second
release of unchanged content, so the validator reads what the bake recorded
rather than the previous card, which it may not have.

Done (2026-11-23): FED-01, FED-02 and FED-05 checks, with a `doi` and a
`source_organization` answer, `sourceOrganization` in the card model and the
Croissant plugin, and the DOI written into the BibTeX citation. A dataset card
has no DOI of its own until one is assigned.

Done (2026-11-23): STR-03, STR-04 and FLD-12 checks. FLD-12 reads the scan's
`all-empty` and `one-value` hints, since Collection FDC fields carry no statistics.
STR-03 only checks a declared key, as nothing detects a key that should have been
declared and was not.

Done (2026-11-23): REL-05 check, the first to need the card file's path, in a
second registry `PATH_CHECKS` beside `CHECKS`. A Dataset FDC is compared with
the Collection FDC in its own directory, named by `fdc:collectionCard.file_name`:
a different version, or the same version with a different sha256, means the card
must be generated again. With no collection card beside it the check passes,
since a Dataset FDC is often validated on its own and the bake has already
refused one made from a stale collection card.

Done (2026-11-23): STO-04 and STO-05 checks, from an `access_method` and a
`collection_status` answer, `fdc:accessMethod` and `isLiveDataset` in the card
model and the Croissant plugin. A collection is active or closed and nothing
else, kept as those words rather than a boolean so that a collection nobody has
answered for is not read as a closed one; the bake maps them to the boolean the
card format wants. A Dataset FDC inherits the access method, since that is still
how the file is retrieved, but not the live flag: one dataset file is written
once and is never still receiving data.

Done (2026-11-23): CORE-15, the dataset's time span, derived from the timestamp
role when the collection names one and typed in by a person when it does not.
Both routes end in `temporalCoverage`, an ISO 8601 interval, so a harvester can
filter on dates without parsing the sentence; the check reads that key and
refuses a description still saying the span is not determined.

Done (2026-11-23): FLD-12 reports not checked, not pass, on a card with no scan.
The bake strips the scan as draft only, so the check never had anything to read
on a baked card and passed every one of them. A check may now return
`Unchecked(why)`, which is reported as not checked and counts against
publication; the criterion is really a draft-stage one.

Done (2026-12-22): D3 run against AIDRIN 2026.10.1 on the 2022 POLARIS DJC file
with every role set: 23 of 28 metrics computed in 98 s. Fixed: variable-unit-validation
needs no unit file; eight metrics gained headlines; outliers-custom is not applicable,
since the batch interface cannot carry its rules. Three failures are the data's:
null-count-trend wants a batch column with fewer values, single-attribute-risk refuses
the numeric gen ids as quasi-identifiers, and differential-privacy drops every row
because MACHINE_PARTITION is always empty.

Done (2026-12-23): audit of what AIDRIN results carry to the bakery. Row-level
content is dropped before it reaches the card: duplicity-by-features' duplicate
groups (whole rows) and file-reference-validation's per-value list (row values and
host paths). What remains is aggregate, but names values: constant features give
each constant column's value, and statistical-rates, representation-rate and
feature-relevance give category labels with rates. That is the exposure the scan's
common values already have; for restricted data, a person must still read them
before the card leaves. Also fixed: a relative `--out` failed every AIDRIN group,
since AIDRIN runs in the work directory.

## Open questions

| question | needed by |
|---|---|
| Which licence: decided later by the lab | before the first release |
| `bakery_v2/parbake_link.py` reaches parbake_v2 by relative path, so the two repos must sit side by side and move in step; deferred until packaging is decided | before the first release |

Settled: a changed threshold is a CFDC change, so its DFDCs are regenerated
(REL-05). A finished CFDC drops the combined measurements.

## P2 check on real data (2026-11-10)

Three files from `bakery_test/` (44 MB, 62 MB gz, 269 MB gz), `--full --workers 3
--batch-local-copies --checkpoint-every 20000 --batch-size 5000`, killed with
SIGKILL after 12 s: one file finished, two checkpoints at 280,000 and 860,000
rows keyed on the original files, no partial outputs, no `scan.json`, one
staging directory (316 MB) left. Rerun: both resumed, the finished file kept,
checkpoints removed. Results identical, every column, to an uninterrupted
unstaged run at the same batch size.

## P6 check on real data (2026-11-10)

`public_data_for_test/`: five POLARIS DJC files, 2022 to 2026, 59 MB gzipped,
1,237,446 rows, 66 columns in every file.

| | preview (1,000 rows a file) | full read |
|---|---|---|
| time | 1.3 s | 19 s |
| dataType hints agreeing with djc_v4 | 58 of 66 | 58 of 66 |
| decoding-table hints | 17 (dates and counts among them) | 9, including EXIT_STATUS (135 codes) and EXIT_CODE (131) |
| flags, sentinels | 31, 6 | 30, 6 |

The 8 type differences: three timestamps hinted `sc:DateTime` where djc_v4 has
`sc:Text`; PROJECT_NAME_GENID hinted `sc:Integer` (every one of 1,237,322
filled values is whole) where djc_v4 has `sc:Float`; four columns empty in
every row get no hint where djc_v4 has `sc:Float`. djc_v4's floats follow from
pandas reading empty cells as NaN. djc_v4's `sc:Text` on the timestamps was an
error (confirmed 2026-11-10); the `sc:DateTime` hint stands.

Fixed during P6: a constant sentinel column listed its sentinel twice.

## B2 check on real data (2026-11-10)

The full-read POLARIS DJC draft, imported and unanswered, has 155 MUST gaps:
FLD-02 132 (a description and a type for each of 66 fields), FLD-04 9,
FLD-05 6, RAI-01 2 (USERNAME_GENID, PROJECT_NAME_GENID), CORE-04 2, CORE-06,
CORE-08, RAI-03, VAL-04 one each.

## D5 check on real data (2026-11-10)

A test-only CFDC (`TEST/POLARIS_DJC`, every answer marked TEST ONLY, in a
scratch database) was baked from the full-read POLARIS DJC draft. Against it,
`parbakery.py dataset` read ANL-ALCF-DJC-POLARIS_20220809_20221231.csv.gz in
full (39,432 rows, 2 s): no mismatch; time span 2022-08-01T01:36:01 to
2022-12-31T23:58:08 from END_TIMESTAMP (the file is labelled 20220809);
readiness 11 failed (aidrin not installed), 16 not applicable; JSON-LD
expansion keeps all 63 keys.

## E5 validator coverage (2026-11-10)

`bakery_v2/validate.py` checks every Auto and Both criterion it can from the
card alone. Reported `not checked`: CORE-14 (DOI), FLD-07 and FLD-08 (need the
scan or a person), FILE-05 (live data). REL-05 is checked since 2026-11-23,
from the collection card beside the dataset card. Not run: the
Hugging Face validator (hosted, no package). On the test-only POLARIS cards:
the CFDC passes every MUST and misses CORE-10 (keywords) and CORE-11
(ORCID/ROR); the DFDC passes mlcroissant with records read, and fails AIR-03
and RAI-05 only because AIDRIN is not installed here.

## AIDRIN check on real data (2026-11-10)

AIDRIN 2026.10.1 against ANL-ALCF-DJC-POLARIS_20220809_20221231.csv.gz with
the test-only card's roles (timestamp_column, two quasi-identifiers): 9 metrics
computed, 18 not applicable with the roles they need, 10 s. Headlines:
completeness 0.9392, duplicity 0.0, worst column outliers 0.2292, 29 of 66
features constant, max pairwise correlation 1.0 (CORES_USED ~ CORES_REQUESTED),
k-anonymity 1, entropy risk 0.0431. With thresholds k >= 5 and completeness
>= 0.9: outside and within. Found and fixed: AIDRIN reads no .gz; results are
keyed with underscores; four metrics now require arguments v1 treated as
optional; statistical-rates renamed y-true-column to target-column; no
--version.

## End-to-end check before beta (2026-12-24)

All four stages on POLARIS MACHINESTATUS (4 files, 505 rows), with AIDRIN,
internal and public, CLI and a headless TUI run. Every stage finished.
Fixed: AIDRIN values expanded as JSON-LD terms (mlcroissant crashed on
dataset cards); file names with spaces made invalid content URLs and crashed
`validate --read-records`; a frequency AIDRIN rejects was stored; a
repeating id_column failed re-identification metrics unwarned; the `.md`
left out stages 3 and 4.
