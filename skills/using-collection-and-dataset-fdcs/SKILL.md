---
name: using-collection-and-dataset-fdcs
description: Read an ALCF Dataset FDC (*.dfdc.json) with the Collection FDC it
  belongs to, and use one dataset file correctly. Use before loading or
  analysing a single ALCF data file.
---

FDCs come in two levels. A Collection FDC (CFDC) holds the meanings for every
file in a collection. A Dataset FDC (DFDC) describes one file: it copies the
CFDC's fields, decoding tables, limitations, guidance, roles, audience, license
and keywords, and adds what was measured from the file. Apply the
using-collection-fdcs skill to those copied parts; this skill covers the rest.

## Is the card finished?

A draft is named `NAME.par.dfdc.json` and carries the same markers as a CFDC
draft: the `PARBAKED-DO-NOT-SUBMIT` `conformsTo`, the `PAR-BAKED` banner and
`fdc:draft`. `fdc:draft` `outstanding` lists what is left. Treat it as
unreviewed.

A finished card is named after its ID with `/` as `_`. The ID is the
collection ID plus the file stem: `POLARIS/DJC/jobs_1` is
`POLARIS_DJC_jobs_1.dfdc.json`. `fdc:signOff` is either {`name`, `date`} of the
expert who signed it, or a `reference` to the signed DFDC whose answers it
reuses.

## Check the pair

1. `isPartOf` names the collection.
2. `fdc:collectionCard` {`id`, `version`, `url`, `file_name`, `sha256`} names
   the exact CFDC it was baked from. If the CFDC you hold has a different
   version or SHA-256, the DFDC may be stale: say so.
3. `fdc:collectionSignOff` {`name`, `date`} is that CFDC's sign-off.

## The file

- `distribution` holds one `cr:FileObject`: `contentUrl`, `encodingFormat`,
  `contentSize`, `sha256` and `fdc:compression`. Verify the checksum after
  download; a mismatch means the card does not describe this file.
- `temporalCoverage` is `START/END` in ISO 8601.
- Each field has a `source` {`fileObject`, `extract` {`column`}}: the column it
  is read from.
- A field with placeholder text marks a column the collection card lacks; its
  meaning is unknown.
- `version` is MAJOR.MINOR for the data: MAJOR rises when the file changes in
  place, MINOR when rows are only added. `sdVersion` revises the card alone.

## What was measured

- Each field's `annotation`s are its statistics: `count`, `empty`, `min` and
  `max` or `earliest` and `latest`, `distinct` and `common_values` {`value`,
  `count`}. Use them to sanity-check a load.
- `fdc:readiness` holds one entry per AIDRIN metric:

  | key | meaning |
  |---|---|
  | `group` | the AIDRIN group, e.g. `quality_baseline` |
  | `status` | `computed`, `failed`, or `not applicable` with a `reason` |
  | `value`, `headline` | the result, and its one-number summary |
  | `threshold` | `within` or `outside` the CFDC's guidance, `not set`, or `not a single number` |
  | `read` | `mode` `full` or `preview`, and `rows` read; a preview measured part of the file |
  | `tool`, `fileSha256` | what measured which file |

  Report an `outside` result where it bears on the question.
- `fdc:identifierCheck` {`tool`, `date`, `fileSha256`, `ran`,
  `columnsOfConcern`}: whether the scan for identifying values ran, and which
  columns concerned it.

## Differences from the collection

`fdc:mismatch` holds:

- `unmatchedColumns`: columns the CFDC lacks;
- `missingFields`: CFDC fields absent from the file;
- `meaningFlags` {`field`, `check`, `detail`}: values whose meaning may differ,
  such as wrong types or codes not in a decoding table;
- `notChecked`: checks that could not run;
- `resolved` {`item`, `resolution`}: how a person answered each item.

Treat an item without a resolution as unknown meaning.

`rai:dataLimitations` lists the collection's limitations, then this file's own,
then any `Public release:` notes on identifying values released on purpose.
State those that bear on the question.

## Citing

A DFDC has no citation of its own. Cite the CFDC's `citeAs` at the version in
`fdc:collectionCard`, and name the file and its DFDC `version`.
