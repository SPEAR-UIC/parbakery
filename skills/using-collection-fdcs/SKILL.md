---
name: using-collection-fdcs
description: Read an ALCF Collection FDC (*.cfdc.json, Croissant 1.1 JSON-LD) and
  apply what it says to any file in the collection. Use before loading,
  joining, filtering or summarizing ALCF collection data.
---

FDCs come in two levels. A Collection FDC (CFDC) describes every file in a
collection: one schema, many files. A Dataset FDC (DFDC) describes one file and
inherits its meanings from the CFDC; for those, also apply the
using-collection-and-dataset-fdcs skill. The CFDC is the source of truth for
what the data mean. The `.md` beside a card renders the same card.

## Is the card finished?

A draft is named `NAME.par.cfdc.json` and has all of:

- `conformsTo` `http://mlcommons.org/croissant/PARBAKED-DO-NOT-SUBMIT`;
- a `description` starting `PAR-BAKED. MACHINE GENERATED. NOT REVIEWED BY A
  HUMAN.`;
- an `fdc:draft` key (and often `fdc:scan`, `fdc:suggestions`).

Its meanings are unreviewed. Say so if you must use one.

A finished card is named `ID.cfdc.json`, with `/` in the ID as `_` (ID
`POLARIS/DJC` is `POLARIS_DJC.cfdc.json`). It has:

- `conformsTo` Croissant 1.1 and the ALCF criteria URL;
- `fdc:card` {`kind` `collection`, `formatVersion`, `id`};
- `fdc:signOff` {`name`, `date`}: the expert who approved it. The name
  `UNREVIEWED DRAFT` means nobody did; treat the card as a draft;
- `fdc:validation`: validator runs. `result` is whether the card meets the
  criteria; `publication` `fail` with `publicationGaps` means it is fit for use
  but not yet for publication (no DOI, no ORCID, and so on);
- `version` MAJOR.MINOR.PATCH and `fdc:changeLog` {`version`, `summary`,
  `date`}. Record the version you used.

## Before using the data

1. Read `fdc:audience`. `internal` cards may describe personal information
   released as is; never copy such values into anything public.
2. Read `rai:dataLimitations`, `rai:dataUseCases` and
   `rai:personalSensitiveInformation`. State any that bear on the question.
3. `isLiveDataset` `true` means files are still being added; results are as of
   a date. `false` means the collection is closed.
4. `fdc:accessMethod` says how to get the files; `sourceOrganization` who made
   them.

## Finding the files

`distribution` holds one `cr:FileSet`: `encodingFormat`, `includes` (the file
pattern) and `fdc:compression`. Each file has its own DFDC with a checksum.

## Applying each field

Every column is a field of the `records` record set. Read every cell as text,
then convert by the field.

| key | do |
|---|---|
| `description` | the meaning; trust it over the column name |
| `fdc:descriptionStatus` | `written`, `edited` or `approved`; only `approved` was confirmed by the expert |
| `dataType` | convert to this type (`sc:Integer`, `sc:Float`, `sc:Text`, `sc:Boolean`, `sc:Date`, `sc:DateTime`) |
| `fdc:unit` | carry the unit into every result; `unitless` means none; absent on dates and times |
| `fdc:timeFormat` | {`format`, `timezone`, `resolution`, `intervalSeconds`}: parse with `format`, apply `timezone`; `fixed interval` with `intervalSeconds` gives the expected spacing |
| `fdc:sentinels` | replace each listed value by missing, or by its stated meaning, before any statistic |
| `references` | {`field` {`@id` `TABLE/code`}}: decode through that table (below). A reference to another field means the two share values |
| `fdc:codeDocumentation` | a URL that defines the codes when there is no table |
| `fdc:constantOrEmpty` | why the column carries no information; skip it |
| `fdc:quirks` | known irregularities; handle them explicitly |
| `fdc:join` | what may and may not be joined on this field |
| `fdc:anonymization` | {`status`, `method`}; see below |
| `fdc:recommendedImprovements` | how the source data could improve; no effect on reading |

A field whose description is `NOT REVIEWED -- a human must write this
description.` is undescribed: do not guess its meaning.

### Decoding tables

A decoding table is a record set with `dataType` `sc:Enumeration`, fields
`TABLE/code` and `TABLE/meaning`, and inline `data` rows mapping each code to
its meaning. A code absent from the table has unknown meaning; say so, do not
guess.

### Anonymization

| status | meaning |
|---|---|
| `not identifying` | no person can be found from it |
| `pseudonymized` | consistent surrogates: equal values are one entity; the value itself means nothing. `method` says how |
| `anonymized` | identity removed; `method` says how |
| `identifying` | points to a person; never publish it |

## Readiness

`fdc:readinessGuidance` lists {`metric`, `meaning`, `threshold` {`comparison`,
`value`}}: what each AIDRIN metric means for this collection and the bound that
matters. `fdc:aidrinRoles` names the columns AIDRIN treats as timestamp,
target, identifiers and so on. Measured values are on each DFDC.

## Citing

Cite with `citeAs` and the card's `version`. Derived work cites as
`fdc:citingDerivedWork` says.
