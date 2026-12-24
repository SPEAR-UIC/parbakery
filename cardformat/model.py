"""parbake_v2/cardformat/model.py - a card's facts in no format's terms

A format plugin reads a card file into these classes; the bakery's FDC checks read only these.
A fact the card does not state is None or empty; the reader never judges.

Authors: Melanie Cornelius
"""

from dataclasses import dataclass, field

# Atomic data types (FLD-02); a type the format names but this list lacks is read as None.
TYPES = ("text", "integer", "float", "boolean", "date", "datetime")
NUMERIC = ("integer", "float")
TEMPORAL = ("date", "datetime")


@dataclass
class Agent:
    """A creator or publisher: an organization or a person, or a bare name if kind is None."""
    name: str | None = None
    identifier: str | None = None
    kind: str | None = None


@dataclass
class Program:
    """Software that generated the card (CORE-14)."""
    name: str | None = None
    version: str | None = None


@dataclass
class Change:
    """One change-log entry (VER-06)."""
    version: str | None = None
    revision: str | None = None
    summary: str | None = None
    date: str | None = None


@dataclass
class FileSet:
    """Every file of a collection, by format and name pattern (STO-01 to STO-03)."""
    id: str | None = None
    name: str | None = None
    media_type: str | None = None
    compression: str | None = None
    pattern: str | None = None


@dataclass
class FileObject:
    """One file (STO-06)."""
    id: str | None = None
    name: str | None = None
    url: str | None = None
    media_type: str | None = None
    compression: str | None = None
    size: str | None = None
    sha256: str | None = None


@dataclass
class TimeFormat:
    """How a date or time field is written (FLD-06 to FLD-08)."""
    format: str | None = None
    timezone: str | None = None
    resolution: str | None = None
    interval_seconds: float | None = None


@dataclass
class Sentinel:
    """A value standing for something other than itself (FLD-10)."""
    value: str | None = None
    meaning: str | None = None


@dataclass
class Anonymization:
    """A field's anonymization status and method (RAI-01, RAI-02)."""
    status: str | None = None
    method: str | None = None


@dataclass
class Field:
    """One column."""
    id: str | None = None
    name: str | None = None
    description: str | None = None
    description_status: str | None = None
    type: str | None = None
    unit: str | None = None
    time_format: TimeFormat | None = None
    references: list[str] = field(default_factory=list)
    code_documentation: str | None = None
    sentinels: list[Sentinel] = field(default_factory=list)
    constant_or_empty: str | None = None
    quirks: str | list | None = None
    improvements: str | list | None = None
    join: dict | None = None
    anonymization: Anonymization | None = None
    source_file: str | None = None
    source_column: str | None = None
    statistics: dict = field(default_factory=dict)


@dataclass
class RecordSet:
    """A set of records and the fields each has (STR-04)."""
    id: str | None = None
    name: str | None = None
    description: str | None = None
    fields: list[Field] = field(default_factory=list)
    key: str | None = None


@dataclass
class DecodingTable:
    """Codes and their meanings (FLD-09)."""
    id: str | None = None
    name: str | None = None
    description: str | None = None
    key: str | None = None
    field_ids: list[str] = field(default_factory=list)
    codes: dict = field(default_factory=dict)


@dataclass
class Guidance:
    """How to read one readiness metric, with its threshold if known (AIR-08, AIR-09)."""
    metric: str | None = None
    meaning: str | None = None
    comparison: str | None = None
    threshold: float | None = None


@dataclass
class Metric:
    """One computed readiness metric (AIR-01 to AIR-07, AIR-10)."""
    name: str | None = None
    group: str | None = None
    status: str | None = None
    reason: str | None = None
    value: object = None
    headline: float | None = None
    file_sha256: str | None = None
    read_mode: str | None = None
    rows_read: int | None = None
    read_via: str | None = None
    threshold_result: str | None = None
    tool: Program | None = None


@dataclass
class IdentifierCheck:
    """The scan for identifying values (RAI-03)."""
    ran: bool = False
    tool: str | None = None
    date: str | None = None
    file_sha256: str | None = None
    columns_of_concern: list = field(default_factory=list)


@dataclass
class MeaningFlag:
    """A field whose meaning may differ in the dataset (REL-03)."""
    field: str | None = None
    check: str | None = None
    detail: str | None = None


@dataclass
class Mismatch:
    """How a dataset differs from its collection card, and each resolution (REL-02, REL-03, REL-06)."""
    unmatched_columns: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    meaning_flags: list[MeaningFlag] = field(default_factory=list)
    not_checked: list = field(default_factory=list)
    resolved: dict = field(default_factory=dict)


@dataclass
class CollectionRef:
    """The collection card a dataset card was generated from (REL-04, REL-05)."""
    id: str | None = None
    version: str | None = None
    url: str | None = None
    file_name: str | None = None
    sha256: str | None = None


@dataclass
class SignOff:
    """An expert's sign-off, or the signed card relied on (VAL-05 to VAL-07)."""
    name: str | None = None
    date: str | None = None
    reference: str | None = None


@dataclass
class ValidatorRun:
    """One validator's recorded result (VAL-02)."""
    name: str | None = None
    version: str | None = None
    criteria: str | None = None
    date: str | None = None
    result: str | None = None
    advisory: bool = False
    detail: str | None = None
    file: str | None = None
    rows_read: int | None = None
    # Whether the card's records were loaded (VAL-03); None when they were not tried.
    records_read: bool | None = None
    publication: str | None = None
    publication_gaps: list = field(default_factory=list)


@dataclass
class Draft:
    """What marks a card unfinished, and what is left (VAL-04)."""
    status: str | None = None
    generated_at: str | None = None
    outstanding: list = field(default_factory=list)
    needs_review: bool | None = None


@dataclass
class Card:
    """A collection or dataset card."""
    kind: str | None = None
    card_id: str | None = None
    format_version: object = None

    # What the format itself says (CORE-01 to CORE-03, RAI-07, VAL-04).
    format: str | None = None
    format_release: str | None = None
    criteria_version: str | None = None
    declares_dataset: bool = False
    undefined_terms: list[str] = field(default_factory=list)
    responsible_ai_vocabulary: str | None = None
    draft_format: bool = False
    texts: list[str] = field(default_factory=list)

    name: str | None = None
    description: str | None = None
    url: str | None = None
    identifier: str | None = None
    creators: list[Agent] = field(default_factory=list)
    publishers: list[Agent] = field(default_factory=list)
    # The organization that produced the data; DataCite's Publisher derives from it (FED-05).
    source_organization: Agent | None = None
    # How the data are retrieved (STO-04), and whether the collection still grows (STO-05).
    access_method: str | None = None
    is_live: bool | None = None
    # Who the collection is released to: "internal" or "public", never both.
    audience: str | None = None
    # Federal publication: DOE contract (FED-03), program office (FED-04), OSTI product
    # type (FED-06), report number (FED-08), contact (FED-09), and how to get restricted data (FED-16).
    contract_number: str | None = None
    program_office: str | None = None
    osti_product_type: str | None = None
    report_number: str | None = None
    contact: str | None = None
    access_procedure: str | None = None
    # The period the data cover, as an ISO 8601 interval "start/end" (CORE-15).
    temporal_coverage: str | None = None
    license: str | None = None
    citation: str | None = None
    keywords: list[str] = field(default_factory=list)
    language: str | None = None
    derived_work_citation: str | None = None
    limitations: list = field(default_factory=list)
    intended_uses: list = field(default_factory=list)
    personal_information: object = None
    improvements: object = None

    date_created: str | None = None
    date_published: str | None = None
    date_modified: str | None = None
    version: str | None = None
    revision: str | None = None
    change_log: list[Change] = field(default_factory=list)
    generated_by: list[Program] = field(default_factory=list)

    file_sets: list[FileSet] = field(default_factory=list)
    files: list[FileObject] = field(default_factory=list)
    record_sets: list[RecordSet] = field(default_factory=list)
    tables: list[DecodingTable] = field(default_factory=list)

    aidrin_roles: dict = field(default_factory=dict)
    guidance: list[Guidance] = field(default_factory=list)
    readiness: list[Metric] = field(default_factory=list)
    identifier_check: IdentifierCheck | None = None
    mismatch: Mismatch | None = None
    part_of: str | None = None
    collection: CollectionRef | None = None
    collection_sign_off: SignOff | None = None
    sign_off: SignOff | None = None
    validation: list[ValidatorRun] = field(default_factory=list)

    # A draft's state, and the tools' working data, carried through unread.
    draft: Draft | None = None
    scan: dict | None = None
    suggestions: dict | None = None

    # Keys the reader does not know: a writer added something the reader must learn.
    unread: list[str] = field(default_factory=list)

    @property
    def fields(self):
        """Return the fields of the first record set: the records' own; decoding tables are apart."""
        return self.record_sets[0].fields if self.record_sets else []
