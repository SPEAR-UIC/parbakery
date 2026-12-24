# Card format

What a card holds, and how each card format writes it. The criteria themselves
are in [criteria/fdc_acceptance_criteria.csv](criteria/fdc_acceptance_criteria.csv);
this file names criteria by ID only and never restates them.

A card is held in two layers:

- **The card model** (`cardformat/model.py`): the card's facts in the
  standard's terms. parbake_v2 and bakery_v2 build it; the bakery's checks read
  it. Nothing in the model is specific to a format.
- **A card format plugin** (`cardformat/croissant.py` for now): reads a card file
  into the model, writes the model as a card file, and checks the format's own
  rules. Cards are written in the format `settings.CARD_FORMAT` names
  (`croissant`); any format a plugin claims can be read.

The tables below give each part of the model, what it holds, the key the
Croissant plugin writes it under, and the criteria it answers.

## Two cards

A **Collection FDC** describes a collection: a directory of files with one
schema. It holds what the data mean. A person finishes it in the bakery and
signs it.

A **Dataset FDC** describes one file in a collection. It copies the collection
card's meaning unchanged and adds what was measured from the file: its
checksum, statistics, readiness metrics, and any mismatch with the collection
card.

## Files

A card file is `<stem><kind><extension>`. The extension is the plugin's
(`.json` for Croissant); the kinds are in `cards.py`.

| card | draft | finished |
|---|---|---|
| Collection FDC | `NAME.par.cfdc.json` | `ID.cfdc.json` |
| Dataset FDC | `NAME.par.dfdc.json` | `ID.dfdc.json` |

Each card file has a Markdown rendering beside it, `<stem><kind>.md`, made by
`card_markdown.py` from the card as written. A collection's card ID is given at
its first bake, such as `POLARIS/DJC`; a dataset card's ID is the collection's
ID followed by the file's stem. In file names, `/` becomes `_`.

## The collection card

| model | holds | Croissant | criteria |
|---|---|---|---|
| (vocabulary) | every term the card uses | `@context` | CORE-01 |
| (type) | a dataset | `@type`: `sc:Dataset` | CORE-02 |
| `criteria_version` | the FDC criteria version; the plugin adds its own format and version | `conformsTo` | CORE-03 |
| `name`, `description` | the collection's name and what it contains | `name`, `description` | CORE-04 to CORE-06 |
| `creators`, `publishers` | organizations or people, with ORCID or ROR where known | `creator`, `publisher` | CORE-07, CORE-12 |
| `date_created`, `date_published`, `date_modified` | ISO 8601 dates | `dateCreated`, `datePublished`, `dateModified` | CORE-08, VER-05 |
| `license` | a license URL | `license` | CORE-09 |
| `citation` | BibTeX, including the version | `citeAs` | CORE-10 |
| `keywords` | | `keywords` | CORE-11 |
| `derived_work_citation` | how derived work should cite the data | `fdc:citingDerivedWork` | CORE-13 |
| `generated_by` | each program that made the card, with its version | `fdc:generatedBy` | CORE-14 |
| `language` | | `inLanguage` | CORE-16 |
| `url` | the landing page, a dataset card's own or else its collection's; needed for publication only | `url` | FED-11 |
| `file_sets` | the files: encoding format, compression if any, file pattern | `distribution`: one `cr:FileSet` | STO-01 to STO-03 |
| `record_sets` | `records`: one field per column | `recordSet` | STR-04 |
| `tables` | decoding tables: each code and its meaning | `recordSet`: one `sc:Enumeration` each | FLD-09 |
| `audience` | who the collection is released to: `internal` or `public` | `fdc:audience` | none |
| `contract_number`, `program_office` | the DOE prime contract and the sponsoring program office; the bakery defaults them to AC02-06CH11357 and ASCR | `funding`: one `sc:Grant`, its `identifier` and `funder` `name` | FED-03, FED-04 |
| `osti_product_type` | the OSTI product type; the bakery defaults it to `DA` | `fdc:ostiProductType` | FED-06 |
| `report_number` | the report or product number, where one is assigned | `fdc:reportNumber` | FED-08 |
| `contact` | who answers questions about the data; the bakery defaults it to support@alcf.anl.gov | `fdc:contact` | FED-09 |
| `access_procedure` | how to obtain the data; needed only for an internal collection | `fdc:accessProcedure` | FED-16 |
| `limitations` | known limitations; a dataset card's follow its collection's | `rai:dataLimitations` | RAI-04 |
| `intended_uses` | the uses the data are intended for | `rai:dataUseCases` | RAI-06 |
| `personal_information` | personal or sensitive information the data hold | `rai:personalSensitiveInformation` | RAI-07 |
| `aidrin_roles` | which columns AIDRIN treats as timestamp, sensitive and so on | `fdc:aidrinRoles` | used for AIR-04, AIR-05 |
| `guidance` | per metric: what it means, and a threshold if one is known | `fdc:readinessGuidance` | AIR-08, AIR-09 |
| `improvements` | changes the data team could make; never blocks a bake | `fdc:recommendedImprovements` | none |
| `version` | MAJOR.MINOR.PATCH | `version` | VER-01, VER-04 |
| `change_log` | one entry per version: version, summary, date | `fdc:changeLog` | VER-06 |
| `kind`, `format_version`, `card_id` | `collection`, the card layout's version (`cards.FORMAT_VERSION`), the card ID | `fdc:card` | none |
| `sign_off` | the expert's name and the date | `fdc:signOff` | VAL-05, VAL-06 |
| `validation` | each validator run: name, version, result (no date, so a card baked again from the same content keeps its bytes); the FDC validator's run also gives the publication result and what keeps the card from it, and whether the records were read (`recordsRead`) | `fdc:validation` | VAL-02, VAL-03 |

parbake proposes the file set's format and pattern from the file names, digit
runs becoming `*`; a person confirms them.

## Fields

Every column is one field of the `records` record set, with the ID
`records/<column>`.

| model | holds | Croissant | criteria |
|---|---|---|---|
| `description` | what the field means | `description` | FLD-03, FLD-11 |
| `description_status` | `written`, `edited` or `approved` by the expert | `fdc:descriptionStatus` | FLD-04 |
| `type` | one of `text`, `integer`, `float`, `boolean`, `date`, `datetime` | `dataType`: `sc:Text` and so on | FLD-02 |
| `unit` | the unit, or `unitless`; absent on date and time fields | `fdc:unit` | FLD-05 |
| `time_format` | on date and time fields: format, timezone, and resolution (`event-driven`, or `fixed interval` with its seconds) | `fdc:timeFormat` | FLD-06 to FLD-08 |
| `references` | a decoding table, or a field it shares values with | `references` | FLD-09, STR-02 |
| `code_documentation` | the URL of documentation defining the field's codes, where no decoding table can be given | `fdc:codeDocumentation` | FLD-09 |
| `sentinels` | each sentinel value and its meaning | `fdc:sentinels` | FLD-10 |
| `constant_or_empty` | why a constant or empty column is there | `fdc:constantOrEmpty` | FLD-12, FLD-13 |
| `quirks` | known irregularities | `fdc:quirks` | FLD-15 |
| `join` | what a person states about joining on this field | `fdc:join` | STR-01, STR-05, STR-06 |
| `anonymization` | status (`not identifying`, `anonymized`, `pseudonymized`, `identifying`), and the method for the middle two | `fdc:anonymization` | RAI-01, RAI-02 |
| `improvements` | changes the data team could make to this column | `fdc:recommendedImprovements` | none |

## The dataset card

The dataset card starts as a copy of the collection card's content. The
collection's version, dates, citation, URL, identifier, change log, sign-off,
validation results and file set are left out, because the dataset card has its
own. The fields follow the file's columns. A column the collection card lacks
gets a placeholder field that a person must replace.

It then adds:

| model | holds | Croissant | criteria |
|---|---|---|---|
| `part_of` | the collection card's URL, or its ID until it has one | `isPartOf` | REL-01 |
| `files` | the file: URL, media type, size, SHA-256 | `distribution`: one `cr:FileObject` | STO-06 |
| `source_file`, `source_column` on each field | the column the field is read from | `source` | FLD-01 |
| `statistics` on each field | count, empty, min and max or earliest and latest, distinct and common values where exact | `annotation` | FLD-14 |
| `collection` | the collection card's ID, version, URL, file name and SHA-256 | `fdc:collectionCard` | REL-04, REL-05 |
| `collection_sign_off` | the collection card's sign-off | `fdc:collectionSignOff` | none |
| `identifier_check` | the scan for identifying values: tool, date, file checksum, whether it ran, columns of concern | `fdc:identifierCheck` | RAI-03 |
| `mismatch` | unmatched columns, missing fields, meaning flags, and a person's resolution of each | `fdc:mismatch` | REL-02, REL-03, REL-06 |
| `readiness` | per metric: status, value, file checksum, rows read and whether the read was full or a preview, tool | `fdc:readiness` | AIR-01 to AIR-07, AIR-10 |
| `version`, `revision` | MAJOR.MINOR for the data; a revision for card-only changes | `version`, `sdVersion` | VER-01 to VER-03 |
| `sign_off` | the expert's name and date, or the ID of the signed dataset card it relies on | `fdc:signOff` | VAL-06, VAL-07 |

## Versions

A collection card is 1.0.0 at its first bake. A later bake makes a new version
only when the content changed, raises the part asked for (MINOR unless told
otherwise), and needs a change summary.

A dataset card is 1.0, with revision 1.0.0, at its first bake. A changed file
raises MAJOR. A card change with the same file raises only the revision.

Content is compared in the model, so writing a card in another format is never
a new version.

## Drafts

A draft is built to fail validation until a person finishes it (VAL-04):

- `draft_format`: the card declares no real format. Croissant: `conformsTo`
  names one that does not exist.
- The description starts with a banner saying the card is machine generated
  and not reviewed.
- A field nobody has described carries placeholder text instead of a
  description.
- `draft`: what is still outstanding (`fdc:draft`).

A collection draft from parbake also carries `scan`, what the scan measured,
and `suggestions`, what the scan proposes for each field (`fdc:scan`,
`fdc:suggestions`). The plugin writes both exactly as given. A person accepts
or dismisses each suggestion in the bakery. Neither appears in a finished card.

## How the Croissant plugin writes

- Empty values are left out, and keys come in one fixed order. An absent list
  therefore means an empty one.
- A creator or publisher is an `sc:Organization` or `sc:Person`.
- A field's source is a `cr:FileObject` or `cr:FileSet` column, whichever the
  card has.
- A decoding table is a record set of `code` and `meaning` fields, typed
  `sc:Enumeration`, with its rows inline and `code` as its key (STR-03).
- Each statistic is a `cr:Field` annotation; counts are typed as cardinalities,
  minima and maxima as `sc:minValue` and `sc:maxValue`.
- Keys of our own carry the `fdc:` prefix, defined in `@context`, so every key
  survives JSON-LD expansion (CORE-01).

Its own checks (VAL-01) are the Croissant 1.1 spec's MUST rules: the required
dataset properties (`url` only for publication), typed file entries, unique
`@id`s, references that resolve, enumerations with a key, and terms that expand.
When mlcroissant is installed it runs as well; its result is recorded as
advisory and never decides. On a collection card, which names no file, its
errors for fields without a source are dropped, and the record says so.

## Adding a card format

A new format is one module in `cardformat/`, listed in `FORMATS`. It provides
what `cardformat/__init__.py` lists: an ID, a name and version, a file
extension, `claims`, `read`, `write`, `structure` and `cross_check`. `read` and
`write` must be inverses on every card the tools write. No FDC check and no
builder changes.
