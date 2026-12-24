"""parbake_v2/cfdc.py - a collection foundation data card draft, from a scan

Every judgement is left to the bakery; it fails validation on purpose.

Authors: Melanie Cornelius
"""

import datetime
import mimetypes
import os
import re

from card_markdown import render_markdown, table_cell
from cardformat import model, writer
from cards import BANNER, FIELD_PLACEHOLDER, FORMAT_VERSION
from settings import PROGRAM_NAME, PROGRAM_VERSION

# Written into the draft, so the list travels with it.
OUTSTANDING = [
    "Name the collection and describe its contents and source system.",
    "Describe every field and give it a data type.",
    "Give every numeric field a unit or say it is unitless; give timestamps a format, timezone and resolution.",
    "Link coded fields to decoding tables; document sentinel values; explain empty and constant fields.",
    "State the anonymization status of every identifying or quasi-identifying field.",
    "Set the AIDRIN roles and write guidance, with thresholds where known, for each readiness metric.",
    "Record the license, citation, creator and publisher.",
    "Record known limitations and intended uses.",
    "Sign off.",
]


def field(name):
    """Return an undescribed, untyped field for one column."""
    return model.Field(id=f"records/{name}", name=name, description=FIELD_PLACEHOLDER)


def name_pattern(names):
    """Return one glob matching every name: digit runs become *, else a shared prefix and suffix."""
    shapes = {re.sub(r"[0-9]+", "*", name) for name in names}
    if len(shapes) == 1:
        return shapes.pop()
    prefix = os.path.commonprefix(names)
    suffix = os.path.commonprefix([name[len(prefix):][::-1] for name in names])[::-1]
    return f"{prefix}*{suffix}"


def file_set(manifest, summary):
    """Return the proposed file set: the collection's files by format and name pattern."""
    differing = {entry["name"] for entry in summary["files_differing"]}
    names = sorted(entry["name"] for entry in manifest["files"]
                   if entry["ok"] and entry["name"] not in differing)
    types = {mimetypes.guess_type(name) for name in names}
    media_type, compression = types.pop() if len(types) == 1 else (None, None)
    return model.FileSet(id="files", name="files", media_type=media_type or "text/csv",
                         compression=compression, pattern=name_pattern(names))


def description(manifest, summary):
    """Return the draft's description: banner, what was scanned, what is left."""
    lines = [
        BANNER,
        "",
        f"Collection {manifest['collection']}: {summary['files_matching']} of "
        f"{len(manifest['files'])} CSV files in {manifest['directory']} share "
        f"{len(summary['columns'])} columns.",
        "",
        "Outstanding:",
    ]
    return "\n".join(lines + [f"  - {item}" for item in OUTSTANDING])


def scan_evidence(manifest, summary):
    """Return what the scan saw, for the expert: the draft's scan block."""
    differing = {entry["name"] for entry in summary["files_differing"]}
    files = [dict(entry, columns_match=entry["name"] not in differing) for entry in manifest["files"]]
    evidence = {key: manifest[key] for key in ("directory", "machine", "scanned_at", "scanned_by",
                                               "rows_read_per_file", "other_files",
                                               "subdirectories")}
    evidence.update({key: summary[key] for key in ("columns", "schema_fingerprint",
                                                   "files_differing", "identifier_check_ran",
                                                   "measurements", "identifiers")})
    evidence["files"] = files
    return evidence


def build_draft(manifest, summary):
    """Return the CFDC draft as a model.Card."""
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    records = model.RecordSet(id="records", name="records",
                              description=f"{BANNER} One record per row of any member file.",
                              fields=[field(name) for name in summary["columns"]])
    return model.Card(
        kind="collection", format_version=FORMAT_VERSION, draft_format=True,
        name=manifest["collection"], description=description(manifest, summary),
        file_sets=[file_set(manifest, summary)], record_sets=[records],
        generated_by=[model.Program(name=PROGRAM_NAME, version=PROGRAM_VERSION)],
        draft=model.Draft(status=BANNER, generated_at=now, outstanding=OUTSTANDING),
        scan=scan_evidence(manifest, summary), suggestions=summary["suggestions"])


def draft_markdown(draft):
    """Return the draft as Markdown: the usual rendering, then the scan and the hints."""
    scan = draft.scan
    lines = [render_markdown(draft), "## Scan", "",
             f"- Directory: `{scan['directory']}`",
             f"- Machine: {scan['machine'] or 'not given'}",
             f"- Rows read per file: {scan['rows_read_per_file'] or 'all'}",
             f"- Schema fingerprint: `{scan['schema_fingerprint']}`",
             f"- Files: {len(scan['files'])}, differing: {len(scan['files_differing'])}",
             ""]
    for differing in scan["files_differing"]:
        lines.append(f"- `{differing['name']}` differs: missing {differing['missing']}, "
                     f"extra {differing['extra']}, reordered {differing['reordered']}")
    lines += ["", "## Suggestions", "",
              "| column | suggest | value | rule | reason |", "|---|---|---|---|---|"]
    for column, hints in (draft.suggestions or {}).items():
        for each in hints:
            value = each["value"]
            if isinstance(value, list):
                value = ", ".join(value)
            lines.append("| " + " | ".join(table_cell(part) for part in (
                column, each["suggest"], value, each["rule"], each["reason"])) + " |")
    return "\n".join(lines) + "\n"


def draft_files(manifest, summary):
    """Return (card text, Markdown text) of the CFDC draft."""
    plugin = writer()
    text = plugin.write(build_draft(manifest, summary))
    return text, draft_markdown(plugin.read(text))
