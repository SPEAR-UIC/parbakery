#!/usr/bin/env python3
"""parbake_v2/card_markdown.py - render a card as Markdown, from the card model

Usage: python3 card_markdown.py CARD [OUT | -o OUT]
No output path: write to stdout. Output is deterministic.

Authors: Melanie Cornelius
"""

import argparse
import sys
from pathlib import Path

from cardformat import UnknownFormat, plugin_for

TYPE_NAMES = {"text": "Text", "integer": "Integer", "float": "Float", "boolean": "Boolean",
              "date": "Date", "datetime": "DateTime"}
FOOTER = ("*Rendered from the card file, which is the source of truth: edit it and regenerate; "
          "do not edit this document by hand.*")
VALUE_WIDTH = 60
STRUCTURED = "structured: see the card file"


def table_cell(value):
    """Return value as one line with pipes escaped, for a table cell."""
    return " ".join(str(value if value is not None else "").split()).replace("|", "\\|")


class Markdown:
    """Markdown lines; every block ends with one blank line, never two."""

    def __init__(self):
        """Start with no lines."""
        self.lines = []

    def line(self, text=""):
        """Add one line."""
        self.lines.append(text)

    def blank(self):
        """Add a blank line unless the last line is blank."""
        if self.lines and self.lines[-1] != "":
            self.lines.append("")

    def paragraph(self, text):
        """Add a paragraph."""
        self.line(str(text))
        self.blank()

    def heading(self, level, text):
        """Add a heading of the given level."""
        self.blank()
        self.line(f"{'#' * level} {text}")
        self.blank()

    def bullet(self, text, indent=0):
        """Add a bullet, indented four spaces per level."""
        self.line(f"{'    ' * indent}- {text}")

    def table(self, headers, rows):
        """Add a table; nothing if there are no rows."""
        if not rows:
            return
        self.line("| " + " | ".join(table_cell(each) for each in headers) + " |")
        self.line("|" + "|".join("---" for _ in headers) + "|")
        for row in rows:
            self.line("| " + " | ".join(table_cell(each) for each in row) + " |")
        self.blank()

    def text(self):
        """Return the document, ending in one newline."""
        return "\n".join(self.lines).rstrip("\n") + "\n"


def conformance(card):
    """Return what the card conforms to, in words."""
    if card.draft_format:
        return "nothing yet: this is a draft"
    parts = []
    if card.format:
        parts.append(f"{card.format} {card.format_release}")
    if card.criteria_version:
        parts.append(f"FDC criteria {card.criteria_version}")
    return ", ".join(parts)


def write_title(md, card):
    """Write the name and description."""
    md.line(f"# {card.name or 'unnamed dataset'}")
    md.blank()
    if card.description:
        md.paragraph(card.description)


def write_metadata(md, card):
    """Write publisher, version, dates, landing page, keywords and conformance."""
    # No publisher: use the creator; for facility data they are the same.
    publishers = card.publishers or card.creators
    bullets = []
    if publishers:
        bullets.append(f"**Publisher:** {', '.join(str(each.name) for each in publishers)}")
    source = card.source_organization
    status = None if card.is_live is None else ("active, still receiving data" if card.is_live else "closed")
    for value, label in ((source.name if source else None, "Source organization"),
                         (card.version, "Version"), (card.date_published, "Published"),
                         (card.date_modified, "Last modified"), (card.url, "Landing page"),
                         (card.access_method, "Access"), (status, "Status"),
                         (card.audience, "Audience"), (card.access_procedure, "Access procedure"),
                         (card.contract_number, "DOE contract"), (card.program_office, "Sponsoring office"),
                         (card.osti_product_type, "OSTI product type"),
                         (card.report_number, "Report number"), (card.contact, "Contact"),
                         (card.temporal_coverage, "Time span"),
                         (", ".join(str(each) for each in card.keywords), "Keywords"),
                         (conformance(card), "Conforms to")):
        if value:
            bullets.append(f"**{label}:** {value}")
    if not bullets:
        return
    md.heading(2, "Dataset metadata")
    for each in bullets:
        md.bullet(each)
    md.blank()


def write_license(md, card):
    """Write the license."""
    if card.license:
        md.heading(3, "License")
        md.paragraph(card.license)


def write_citation(md, card):
    """Write the citation."""
    if card.citation:
        md.heading(3, "Citation")
        md.paragraph(f"> {card.citation}")


def write_files(md, card):
    """Write each file or set of files with its format and URL."""
    entries = [(each.name or each.id, each.media_type, None) for each in card.file_sets]
    entries += [(each.name or each.id, each.media_type, each.url) for each in card.files]
    if not entries:
        return
    md.heading(2, "Files")
    for name, media_type, url in entries:
        md.line(f"- **{name}**")
        if media_type:
            md.bullet(f"Format: {media_type}", indent=1)
        if url:
            md.bullet(f"URL: {url}", indent=1)
    md.blank()


def write_fields(md, card):
    """Write one field table per record set, named when there are several."""
    if not card.record_sets:
        return
    md.heading(2, "Fields")
    for record_set in card.record_sets:
        if len(card.record_sets) > 1:
            md.heading(3, f"`{record_set.name or record_set.id}`")
        if record_set.description:
            md.paragraph(record_set.description)
        md.table(["Field", "Type", "Meaning"],
                 [[f"`{field.name}`", TYPE_NAMES.get(field.type, ""), field.description or ""]
                  for field in record_set.fields])


def write_tables(md, card):
    """Write one table of codes and meanings per decoding table."""
    if not card.tables:
        return
    md.heading(2, "Value decodings")
    for table in card.tables:
        md.heading(3, f"`{table.name or table.id}`")
        if table.description:
            md.paragraph(table.description)
        md.table(["code", "meaning"], [[code, meaning] for code, meaning in table.codes.items()])


def write_responsible_ai(md, card):
    """Write intended uses, limitations and personal information."""
    sections = [(card.intended_uses, "Intended use / linking"),
                (card.limitations, "Known limitations & data-quality notes"),
                (card.personal_information, "Personal / sensitive information")]
    present = [(values, heading) for values, heading in sections if values]
    if not present:
        return
    md.heading(2, "Responsible AI notes")
    for values, heading in present:
        md.heading(3, heading)
        for value in values if isinstance(values, list) else [values]:
            md.bullet(str(value))
        md.blank()


def brief(value):
    """Return a metric value for a table cell: a number to 4 places, a structure by name, text clipped."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.4g}"
    # Clipped JSON is unreadable; a structured value is read whole in the card file.
    if isinstance(value, (dict, list)):
        return STRUCTURED
    text = str(value)
    return text if len(text) <= VALUE_WIDTH else text[:VALUE_WIDTH - 3] + "..."


def metric_result(metric):
    """Return a metric's headline, else its value in brief, else why it has none."""
    if metric.headline is not None:
        return brief(metric.headline)
    if metric.value is not None:
        return brief(metric.value)
    return metric.reason or ""


def write_readiness(md, card):
    """Write one row per readiness metric."""
    if not card.readiness:
        return
    md.heading(2, "Readiness")
    md.table(["Metric", "Status", "Value or reason", "Threshold"],
             [[each.name, each.status, metric_result(each), each.threshold_result]
              for each in card.readiness])


def write_aidrin_roles(md, card):
    """Write which columns play each AIDRIN role, for a collection card."""
    if card.kind == "dataset" or not card.aidrin_roles:
        return
    md.heading(2, "AIDRIN roles")
    for role, value in sorted(card.aidrin_roles.items()):
        shown = ", ".join(str(each) for each in value) if isinstance(value, list) else value
        md.bullet(f"**{role}:** {shown}")
    md.blank()


def write_guidance(md, card):
    """Write how to read each readiness metric, for a collection card."""
    if card.kind == "dataset" or not card.guidance:
        return
    md.heading(2, "Readiness guidance")
    md.table(["Metric", "Meaning", "Threshold"],
             [[each.metric, each.meaning,
               f"{each.comparison} {each.threshold}" if each.comparison else ""]
              for each in card.guidance])


def write_identifier_check(md, card):
    """Write whether the scan for identifying values ran, and what it flagged."""
    check = card.identifier_check
    if check is None:
        return
    md.heading(2, "Identifier check")
    md.bullet(f"**Ran:** {'yes' if check.ran else 'no'}")
    for value, label in ((check.tool, "Tool"), (check.date, "Date"),
                         (", ".join(str(each) for each in check.columns_of_concern),
                          "Columns of concern")):
        if value:
            md.bullet(f"**{label}:** {value}")
    md.blank()


def write_mismatch(md, card):
    """Write how the dataset differs from its collection card, and each resolution."""
    block = card.mismatch
    if block is None or not (block.unmatched_columns or block.missing_fields or block.meaning_flags
                             or block.not_checked or block.resolved):
        return
    md.heading(2, "Mismatches with the collection card")
    for names, label in ((block.unmatched_columns, "Columns not on the collection card"),
                         (block.missing_fields, "Fields missing from the file")):
        if names:
            md.bullet(f"**{label}:** {', '.join(f'`{each}`' for each in names)}")
    md.blank()
    md.table(["Field", "Check", "Detail"],
             [[f"`{each.field}`", each.check, each.detail] for each in block.meaning_flags])
    md.table(["Field", "Not checked", "Reason"],
             [[f"`{each.get('field')}`", each.get("check"), each.get("reason")]
              if isinstance(each, dict) else ["", each, ""] for each in block.not_checked])
    md.table(["Item", "Resolution"], [[item, text] for item, text in block.resolved.items()])


def sign_off_bullet(label, signed):
    """Return one line saying who signed and when, or which signed card is relied on."""
    if signed.reference:
        return f"**{label}:** relies on signed card {signed.reference} (VAL-07)"
    when = f" on {signed.date}" if signed.date else ""
    return f"**{label}:** {signed.name or 'unnamed'}{when}"


def write_sign_off(md, card):
    """Write the card's sign-off and its collection card's."""
    present = [(label, signed) for label, signed in (("Signed off", card.sign_off),
                                                    ("Collection card signed off",
                                                     card.collection_sign_off)) if signed]
    if not present:
        return
    md.heading(2, "Sign-off")
    for label, signed in present:
        md.bullet(sign_off_bullet(label, signed))
    md.blank()


def write_change_log(md, card):
    """Write one row per change-log entry."""
    if not card.change_log:
        return
    md.heading(2, "Change log")
    md.table(["Version", "Revision", "Date", "Summary"],
             [[each.version, each.revision, each.date, each.summary] for each in card.change_log])


def render_markdown(card):
    """Return the card as a Markdown document."""
    md = Markdown()
    write_title(md, card)
    write_metadata(md, card)
    write_license(md, card)
    write_citation(md, card)
    write_files(md, card)
    write_fields(md, card)
    write_tables(md, card)
    write_responsible_ai(md, card)
    write_aidrin_roles(md, card)
    write_guidance(md, card)
    write_readiness(md, card)
    write_identifier_check(md, card)
    write_mismatch(md, card)
    write_sign_off(md, card)
    write_change_log(md, card)
    md.blank()
    md.line("---")
    md.line(FOOTER)
    return md.text()


def main(argv=None):
    """Read a card in any known format and write its Markdown to a file or stdout."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("card", type=Path, help="the card file")
    parser.add_argument("out", type=Path, nargs="?", help="Markdown file to write (default: stdout)")
    parser.add_argument("-o", "--output", type=Path, help="same as OUT")
    arguments = parser.parse_args(argv)
    if arguments.out and arguments.output and arguments.out != arguments.output:
        parser.error(f"two different output paths: {arguments.out} and {arguments.output}")
    try:
        text = arguments.card.read_text(encoding="utf-8")
        markdown = render_markdown(plugin_for(text).read(text))
    except (OSError, UnknownFormat) as problem:
        sys.exit(f"{arguments.card}: {problem}")
    output = arguments.out or arguments.output
    if output is None:
        sys.stdout.write(markdown)
        return
    output.write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    main()
