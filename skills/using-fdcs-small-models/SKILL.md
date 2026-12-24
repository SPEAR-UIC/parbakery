---
name: using-fdcs-small-models
description: Short rules for using an ALCF Collection FDC (*.cfdc.json) or
  Dataset FDC (*.dfdc.json) to read ALCF data. For small context windows.
---

- Two levels: a CFDC gives meanings for a collection; a DFDC describes one file
  and copies those meanings.
- Draft if `.par.` in the name, `PARBAKED-DO-NOT-SUBMIT` in `conformsTo`, an
  `fdc:draft` key, or `fdc:signOff` name `UNREVIEWED DRAFT`. Say so.
- `fdc:audience` `internal`: never put its values in public output.
- Per field: meaning is `description`; convert by `dataType`; keep `fdc:unit`;
  parse times by `fdc:timeFormat` `format` and `timezone`; treat
  `fdc:sentinels` as missing or as stated; decode through `references` to the
  `TABLE/code` → `TABLE/meaning` rows; skip `fdc:constantOrEmpty`; obey
  `fdc:join`.
- Unknown code or placeholder description: meaning unknown. Do not guess.
- `pseudonymized`: equal values are one entity; the value means nothing.
  `identifying`: never publish.
- State `rai:dataLimitations` that bear on the answer.
- DFDC: verify `sha256`; check `fdc:collectionCard` `version` and `sha256`
  match the CFDC held; treat `fdc:mismatch` items without a resolution as
  unknown; `fdc:readiness` `read` `preview` means part of the file;
  `threshold` `outside` is worth reporting.
- Cite the CFDC's `citeAs` and `version`; for one file add its DFDC `version`.
