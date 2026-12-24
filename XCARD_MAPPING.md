# xCard mapping (draft)

Where each part of the card model (`cardformat/model.py`, [FORMAT.md](FORMAT.md))
goes in a Genesis data card, v2.0.0 (DOI 10.18141/3376151, unpacked at
`references/data-cards-v2.0.0/`). Draft for review, 2026-11-23; nothing is built.

Criteria IDs are those of `criteria/fdc_acceptance_criteria.csv`.

## What the format imposes

1. A card is one `.md` file: YAML front matter, then a Markdown body. The front
   matter is checked against the LinkML schema
   (`datacard_schema/src/genesis_datacard/schema/genesis_datacard.yaml`) with
   `linkml-validate`. The body is not validated.
2. The schema is closed. Every class rejects keys it does not declare, the root
   included, so no `fdc:` keys. Content with no xCard key goes in
   `interoperability.domain_metadata` or in the Markdown body.
3. A `domain_metadata` block holds `name`, `description`, `schema_reference`
   (`type`, `value`, `version`) and `fields`, a list of `name`, `field_value`,
   `data_type`, `unit`, `description`. `field_value` is a string.
4. There is one card type, `xCard.card_type: dataset`.
5. Six flags, `supports_discoverability` to `supports_ai_usability`.
   Discoverability is always `"Yes"`; each `"Yes"` makes that section's
   `*_required` keys required.
6. Two versions: `discoverability.identification.version` (the data) and
   `discoverability.datacard.datacard_version` (the card). Both match
   `N.N` or `N.N.N`. Dates are `YYYY-MM-DD` only.
7. Software versions match `N.N` or `N.N.N`; a Git tag `v2.0.0` is written `2.0.0`.
8. ORCID and ROR identifiers are URLs (`https://ror.org/` plus nine characters).
9. The file is named `genesis_datacard_<snake_case_name>.md`, or
   `genesis_datacard_other_<snake_case_name>.md` outside a Genesis project, and
   the name must equal `discoverability.datacard.filename`.
10. A column is an `interoperability.data_structure.features` entry: `name`,
    `description`, `data_type`, `unit`, `range`, nothing else.

Abbreviations below: `disc.` = `discoverability.`, `int.` = `interoperability.`,
`reuse.` = `reusability.`, `gov.` = `governed_use.`, `ngov.` =
`governed_use.non_sensitivity_governance_metadata.`, `dm` = a `domain_metadata` block.

## The collection card

| model | xCard key | note | criteria |
|---|---|---|---|
| (vocabulary) | the LinkML schema | no context in the card; the closed schema leaves no undefined term | CORE-01 |
| (type) | `xCard.card_type: dataset`, `disc.product_type: Dataset`, `disc.dataset_description.tags.object_type: Dataset` | constants | CORE-02, FED-06 |
| `criteria_version` | `disc.datacard.template_version: "2.0.0"` for the format; the criteria version as each `dm` block's `schema_reference` | | CORE-03 |
| `name` | `disc.identification.name` | | CORE-04 |
| `description` | `disc.dataset_description.dataset_summary` | | CORE-05, CORE-06 |
| `creators` | `disc.authors[]`: `person` or `organization`, `orcid`, `ror_id`, `role` | | CORE-07, CORE-12 |
| `publishers` | `disc.dataset_publisher`: `name`, `ror_id` | one publisher only | CORE-12 |
| `date_created` | `disc.datacard.created_date` | | CORE-08 |
| `date_modified` | `disc.datacard.updated_date` | | CORE-08, VER-05 |
| `date_published` | `int.dates.issued` | a date of the data, not the card; see open decision 3 | CORE-08 |
| `license` | `reuse.license`: `spdx_id`, `name`, `url` | | CORE-09 |
| `citation` | `reuse.citation.preferred_citation`: `author`, `title`, `year`, `howpublished`, `doi`, `url`, `note`; the BibTeX in the body | fields, not BibTeX; the card version goes in `howpublished` | CORE-10, FED-02 |
| `keywords` | `disc.dataset_description.keywords` | | CORE-11 |
| `derived_work_citation` | `reuse.citation.preferred_citation.note` | | CORE-13 |
| `generated_by` | `disc.datacard.created_by[]`: `software` with `name`, `version`, `contribution_date`; `disc.datacard.creation_method: Hybrid` | the signing person follows, in order of contribution | CORE-14 |
| `language` | `disc.datacard.language` | | CORE-16 |
| `identifier` | `disc.identification.primary_id`: `type`, `value` | `doi` once assigned | FED-01 |
| `card_id` | `disc.datacard.id`: `type: local`, `value: POLARIS/DJC` | | none |
| `url` | `accessibility.access.publicly_facing_landing_page_url` | | FED-11 |
| contract number | `disc.sponsor_organizations[].award_number` | | FED-03 |
| program office | `disc.sponsoring_doe_program_office`; `disc.sponsor_organizations[]`: `name`, `ror_id`, `program`, `funding_source` | | FED-04 |
| research organization | `disc.research_organizations[]`: `name`, `ror_id` | | FED-05 |
| OSTI dataset type | `disc.dataset_type` | v2 allows only `Instrument` | FED-07 |
| report number | `reuse.citation.report_number` | | FED-08 |
| contact | `disc.contact[]`: `person` (with `email`) or `organization` (no `email`) | a role address fits only a `person` entry | FED-09, FED-10 |
| access procedure | `accessibility.access_policy.policy_text`, `policy_url`, `authorization_required` | | FED-16 |
| access method | `accessibility.access.current_location`, `intended_repositories[].data_services` | | STO-04 |
| active or closed | `reuse.stewardship.update_frequency` (`Continuously`, `None`, ...) | | STO-05 |
| `file_sets`: media type | `int.data_structure.formats: [text/csv]` | | STO-02 |
| `file_sets`: storage form, compression, pattern | `dm` | no key | STO-01, STO-03 |
| `record_sets` | `int.data_structure.features[]` | one record set; a second has no place | STR-04 |
| `tables` | `dm`; a table in the body | no key | FLD-09 |
| `limitations` | `disc.dataset_description.limitations` | one string; our list is joined | RAI-04 |
| `intended_uses` | `gov.use_governance.intended_use` | | RAI-06 |
| `personal_information` | `ngov.privacy`: `privacy_status`, `pii_status`, `phi_status`, `privacy_control_basis`, `privacy_regime_notes` | | none |
| `aidrin_roles` | `dm` | | AIR-04, AIR-05 |
| `guidance` | `dm` | | AIR-08, AIR-09 |
| `improvements` | body | never blocks a bake | none |
| `version` | `disc.datacard.datacard_version` | see open decision 2 | VER-01, VER-04 |
| `change_log` | `disc.datacard.change_log[]`: `change_date`, `datacard_version`, `summary` | | VER-06 |
| `sign_off` | `gov.review_provenance_companion[]`: `reviewed_by.person`, `review_date`, `review_purpose`, `source_review_reference` (card ID and version) | | VAL-05, VAL-06 |
| `validation` | `gov.review_provenance_companion[]`: `reviewed_by.software` (`name`, `version`), result in `comments` | | VAL-01, VAL-02 |
| `draft` | `disc.release_status: Draft`; answers nobody has given are left out, so `linkml-validate` fails | | VAL-04 |
| `scan`, `suggestions` | a separate file beside the draft | the closed schema refuses them | none |

## Fields

| model | xCard key | note | criteria |
|---|---|---|---|
| `name` | `features[].name` | the column name; `source_file` and `source_column` are dropped | FLD-01 |
| `description` | `features[].description` | | FLD-03 |
| `description_status` | `dm` | | FLD-04 |
| `type` | `features[].data_type`: `string`, `int`, `float`, `boolean`, `date`, `datetime` | free text; the schema suggests `float`, `int`, `string`, `boolean`, `datetime`, `other` | FLD-02 |
| `unit` | `features[].unit` | | FLD-05 |
| `time_format` | `dm` | | FLD-06 to FLD-08 |
| `references` | `dm`; `features[].range` may name the table | | FLD-09, STR-02 |
| `sentinels` | `dm`; missing-value sentinels also in `reuse.data_quality.missing_data_codes[]` (`code`, `description`) | that list belongs to the dataset, so the description names the column | FLD-10 |
| `constant_or_empty` | `dm` | | FLD-12, FLD-13 |
| `quirks` | `dm`; summarized in `reuse.data_quality.known_issues` | | FLD-15 |
| `join` | `dm` | | STR-01, STR-05, STR-06 |
| `anonymization` | `dm`; summarized in `ngov.privacy.pii_status` | | RAI-01, RAI-02 |
| `improvements` | body | | none |

## The dataset card

It keeps the collection card's mapping above and adds:

| model | xCard key | note | criteria |
|---|---|---|---|
| `part_of` | `disc.identification.parent_collection`: `name`, `identifier` | | REL-01 |
| `collection` | `parent_collection.identifier`; version, file name and SHA-256 in `dm` | | REL-04, REL-05 |
| `files` | `accessibility.access.current_location`; `accessibility.dataset_scale`: `record_count`, `record_unit`, `compressed_bytes`, `uncompressed_bytes`; `reuse.integrity`: `checksum_available: "Yes"`, `checksum_type: SHA-256`, `checksum_value` | | STO-06 |
| `statistics` | `features[].range` for minimum and maximum, or earliest and latest; the rest in `dm` | | FLD-14 |
| time span | the description, and `int.data_structure.temporal_coverage`: `start_date`, `end_date` | | CORE-15 |
| own limitations | `disc.dataset_description.limitations` | | RAI-05 |
| `identifier_check` | `gov.review_provenance_companion[]`: `reviewed_by.software`, `review_date`, columns of concern in `comments` | | RAI-03 |
| `mismatch` | `dm`; resolutions summarized in `reuse.data_quality.known_issues` | | REL-02, REL-03, REL-06 |
| `readiness` | `dm`, one field per metric, with read mode, rows and tool in its `description`; the completeness headline in `reuse.data_quality.completeness`; the method in `reuse.data_quality.validation_methods` | | AIR-01 to AIR-07, AIR-10 |
| `version` | `disc.identification.version` (MAJOR.MINOR) | | VER-01, VER-02 |
| `revision` | `disc.datacard.datacard_version` | | VER-03 |
| `collection_sign_off` | `gov.review_provenance_companion[]` | | none |
| `sign_off` | `gov.review_provenance_companion[]` | | VAL-06, VAL-07 |

## Required xCard keys we do not write today

With all six flags `"Yes"`. Source: *constant* (the writer sets it), *derived*
(from the scan or other answers), *site* (entered once for ALCF), *answer* (asked
per collection).

| xCard key | source |
|---|---|
| `disc.datacard.template_version`, `filename`, `creation_method` | constant |
| `disc.identification.project` | site |
| `disc.datacard.sensitivity` (6 required keys) | site |
| `disc.sensitivity` (6 required keys) | answer, defaulting to the site's |
| `disc.release_status` | derived: `Draft` until signed, then `Approved` |
| `disc.workflow.state` | answer |
| `disc.contact` | site |
| `disc.sponsor_organizations`, `research_organizations` | site |
| `int.data_structure.modalities` | derived `tabular`; `time-series` asked |
| `int.provenance.was_generated_by`, `processing_steps` | answer |
| `accessibility.access_policy.access_level`, `accessibility.access.current_location` | answer |
| `reuse.data_quality.completeness`, `known_issues`, `validation_methods` | dataset card: derived; collection card: answer |
| `reuse.integrity` | dataset card: derived; collection card: `checksum_available: "No"` |
| `gov.use_governance.current_use` | answer |
| `ngov.export_control.export_control_status` | site |
| `ngov.privacy.privacy_status`, `pii_status` | derived from field anonymization, confirmed |
| `ngov.rights_release_records.agreement_required`, `public_release_status`, `record_status` | site |
| `gov.compliance.doe_data_management_plan`, `osti_elink2_metadata_compliant`, `irb_approved` | site |
| `ai_usability.ai_usage`: `training_use_status`, `inference_use_status`, `evaluation_use_status`, `restrictions`, `bias_risks`, `safety_considerations`, `human_review_required` | answer |

## xCard content our model lacks

Unsorted. (R): required by xCard when its section's flag is `"Yes"`.

### In our criteria, not built

- [ ] (R) Sponsor organization, contract number, program office: `disc.sponsor_organizations`, `disc.sponsoring_doe_program_office` (FED-03, FED-04)
- [ ] (R) Research organization: `disc.research_organizations` (FED-05)
- [ ] (R) Contact: `disc.contact` (FED-09)
- [ ] Product type, dataset type, report number: `disc.product_type`, `disc.dataset_type`, `reuse.citation.report_number` (FED-06 to FED-08)
- [ ] Access procedure: `accessibility.access_policy.policy_text` (FED-16)
- [ ] Access method: `accessibility.access` (STO-04)
- [ ] Active or closed: `reuse.stewardship.update_frequency` (STO-05)

### Not in our criteria

The card itself

- [ ] (R) Sensitivity of the card itself: `disc.datacard.sensitivity`
- [ ] (R) How the card was made, manual, automated or hybrid: `disc.datacard.creation_method`
- [ ] Each contribution to the card, with date, role and description; a contributor may be an AI model with version and access date: `disc.datacard.created_by`
- [ ] (R) Release status, Draft to Deprecated: `disc.release_status`
- [ ] Links to the version superseded and the version superseding: `disc.identification.supersedes`, `superseded_by`
- [ ] Additional identifiers: `disc.identification.additional_ids`

Description and credit

- [ ] (R) Project: `disc.identification.project`
- [ ] Science domain, OSTI subject categories: `disc.dataset_description.science_domain`
- [ ] Purpose: `disc.dataset_description.purpose`
- [ ] Collection methodology: `disc.dataset_description.collection_methodology`
- [ ] Data characteristics: `disc.dataset_description.data_characteristics`
- [ ] Machine-learning tasks the data suit: `disc.dataset_description.task_category`, `task_subcategory`
- [ ] Contributors, distinct from authors: `disc.contributors`
- [ ] Roles of each author and contributor (CRediT and DataCite): `role`
- [ ] Facilities, with ROR and location: `disc.facilities`
- [ ] Contact validity and succession: `disc.contact.valid_until`, `succession_note`
- [ ] Additional contacts: `disc.additional_contacts`

Sensitivity of the data

- [ ] (R) Overall sensitivity: `disc.sensitivity.overall_sensitivity`
- [ ] (R) Source marking and marking scheme: `source_marking_string`, `source_marking_scheme`
- [ ] (R) Classified, CUI and UCNI status: `classified_status`, `cui_status`, `ucni_status`
- [ ] Classification level and category, CUI categories, dissemination controls, legacy labels, normalized control basis

Workflow

- [ ] (R) Lifecycle state, Raw to Archived: `disc.workflow.state`
- [ ] Whether the data are intermediate: `disc.workflow.is_intermediate`
- [ ] Pipeline stage: `disc.workflow.pipeline_stage`
- [ ] Embargo date: `disc.workflow.embargo_until`

Access

- [ ] (R) Access level, Open, Restricted or Controlled: `accessibility.access_policy.access_level`
- [ ] (R) Current location of the data: `accessibility.access.current_location`
- [ ] Authorization required: `accessibility.access_policy.authorization_required`
- [ ] Intended partner classes: `accessibility.access_policy.intended_partner_classes`
- [ ] Approved environments: `accessibility.access_policy.approved_environments`
- [ ] Repositories, deposit dates, and data services (endpoint, authentication, rate limit): `accessibility.access.intended_repositories`
- [ ] Collection-wide record count and sizes, compressed and uncompressed: `accessibility.dataset_scale`

Provenance

- [ ] (R) What generated the data: `int.provenance.was_generated_by`
- [ ] (R) Processing steps before release: `int.provenance.processing_steps`
- [ ] Source data: `int.provenance.source_data`
- [ ] Instrumentation: `int.provenance.instrumentation`
- [ ] Simulation details: `int.provenance.simulation_details`
- [ ] Software environment (OS, compiler, container, HPC environment): `int.provenance.software_environment`

Structure

- [ ] (R) Modalities, such as tabular or time-series: `int.data_structure.modalities`
- [ ] Character encoding: `int.data_structure.encoding`
- [ ] Version of the data's column schema: `int.data_structure.schema_version`
- [ ] Splits: `int.data_structure.splits`
- [ ] Temporal coverage of the collection: `int.data_structure.temporal_coverage`
- [ ] Spatial coverage: `int.data_structure.spatial_coverage`
- [ ] Data collection start and end dates: `int.dates.data_collection_start`, `data_collection_end`

Related resources and semantics

- [ ] Related datasets, with relationship: `int.related_resources.datasets`
- [ ] Related publications: `int.related_resources.publications`
- [ ] Related software, with relationship: `int.related_resources.software`
- [ ] Related AI models, with relationship: `int.related_resources.ai_models`
- [ ] Schema URL and ontology links: `int.semantic_layer`

Reuse

- [ ] (R) Completeness, in prose: `reuse.data_quality.completeness`
- [ ] (R) Known issues: `reuse.data_quality.known_issues`
- [ ] (R) Validation methods: `reuse.data_quality.validation_methods`
- [ ] Noise characteristics: `reuse.data_quality.noise_characteristics`
- [ ] Uncertainty notes: `reuse.data_quality.uncertainty_notes`
- [ ] Stewardship level and maintainer: `reuse.stewardship.level`, `maintainer`
- [ ] Retention policy: `reuse.stewardship.retention_policy`
- [ ] Versioning strategy: `reuse.stewardship.versioning_strategy`
- [ ] Fixity policy: `reuse.integrity.fixity_policy`
- [ ] Known contractual rights: `reuse.license.known_contractual_rights`
- [ ] Additional licenses: `reuse.additional_licenses`

Governed use

- [ ] (R) Current use: `gov.use_governance.current_use`
- [ ] Permitted use: `gov.use_governance.permitted_use`
- [ ] Out-of-scope use: `gov.use_governance.out_of_scope_use`
- [ ] Prohibited use: `gov.use_governance.prohibited_use`
- [ ] (R) Export control status: `ngov.export_control.export_control_status`
- [ ] Export control basis, foreign-national access: `export_control_basis`, `foreign_national_access_status`
- [ ] (R) Privacy and PII status of the dataset: `ngov.privacy.privacy_status`, `pii_status`
- [ ] PHI status, privacy control basis, privacy notes: `phi_status`, `privacy_control_basis`, `privacy_regime_notes`
- [ ] (R) Agreement required: `ngov.rights_release_records.agreement_required`
- [ ] (R) Public release status: `ngov.rights_release_records.public_release_status`
- [ ] (R) Record status: `ngov.rights_release_records.record_status`
- [ ] IP restriction type, agreement type: `ip_restriction_type`, `agreement_type`
- [ ] (R) DOE data management plan: `gov.compliance.doe_data_management_plan`
- [ ] (R) OSTI E-Link 2 metadata compliance: `gov.compliance.osti_elink2_metadata_compliant`
- [ ] (R) IRB approval: `gov.compliance.irb_approved`
- [ ] Institutional release review: authority, reviewer, date, decontrol date: `gov.review_provenance_companion`

AI usability

- [ ] (R) Training use, with conditions: `ai_usability.ai_usage.training_use_status`, `training_use_conditions`
- [ ] (R) Inference use, with conditions: `inference_use_status`, `inference_use_conditions`
- [ ] (R) Evaluation use, with conditions: `evaluation_use_status`, `evaluation_use_conditions`
- [ ] (R) AI restrictions: `restrictions`
- [ ] (R) Bias risks: `bias_risks`
- [ ] (R) Safety considerations: `safety_considerations`
- [ ] (R) Human review required: `human_review_required`

## Criteria that conflict with the format

| criterion | conflict |
|---|---|
| CORE-01 | says "the card's context"; an xCard has none |
| CORE-10 | requires BibTeX; the xCard citation is fields, so BibTeX lives in the body only |
| CORE-14 | Git tag versions; xCard software versions take no `v` |
| FED-06 | OSTI product type `DA`; xCard writes `Dataset` |
| FED-07 | xCard v2 allows only `Instrument` as dataset type |
| FED-10 | a role address fits only a `person` contact |
| REL-01 | names `isPartOf`, a Croissant term |

## Open decisions

1. **Telling the two cards apart.** Both are `card_type: dataset`. A dataset
   card has `parent_collection`; a collection card does not. Proposed: that is
   the rule, and a `dm` entry states the kind.
2. **Which version is the collection card's.** Proposed: `datacard_version`
   carries the CFDC version (the card is what changes); `identification.version`
   is `1.0.0` for a collection until the collection itself is versioned.
3. **`date_published`.** `int.dates.issued` is the data's issue date. Proposed:
   use it, as Croissant's `datePublished` was.
4. **`domain_metadata` layout.** Proposed: one block per concern (field
   annotations, decoding tables, AIDRIN roles and guidance, readiness, mismatch),
   each with `schema_reference` to the criteria URL; field names as paths, such
   as `EXIT_STATUS.time_format.timezone`; values as strings.
5. **The Markdown body.** Proposed: `card_markdown.py` writes it from the front
   matter, in the template's section order, with no `<metadata_key>` tags. It
   replaces the separate `.md` rendering, since the card is now the `.md`.
6. **Scan evidence and suggestions.** Proposed: a separate `NAME.par.scan.json`.
7. **File names.** `genesis_datacard_` or `genesis_datacard_other_`, and whether
   `.cfdc` and `.dfdc` stay in the name.
