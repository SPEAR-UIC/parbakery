"""parbake_v2/dataset.py - measure one dataset file against its finished CFDC

Writes, under <out>/<STEM>/: STEM.par.dfdc.json and .md, dataset.json, and work/ as a scan does.

Authors: Melanie Cornelius
"""

import dataclasses
import hashlib
import json
from pathlib import Path

from cardformat import card_suffix, plugin_for
from cards import CRITERIA_VERSION, DFDC_DRAFT, DFDC_DRAFT_MARKDOWN_SUFFIX
from dfdc import dfdc_files
from mismatch import mismatch
from readiness import find_aidrin, readiness
from scan import Scan, measure_files, now_text, write_atomically
from settings import CHECKPOINT_DIRECTORY_NAME, CODED_MAX_VALUES, DEFAULT_AIDRIN_COMMAND, \
    DEFAULT_VALUES_TRACKED, GENERATED_BY
from sources import dataset_stem

DATASET_NAME = "dataset.json"
CHUNK = 1 << 20


class NotAFinishedCard(ValueError):
    """The card is not a finished CFDC."""


def read_card(path):
    """Return the finished CFDC at path as a model.Card; raise NotAFinishedCard otherwise."""
    try:
        text = Path(path).read_text(encoding="utf-8")
        card = plugin_for(text).read(text)
    except (OSError, ValueError) as problem:
        raise NotAFinishedCard(f"{path}: {problem}") from problem
    if card.draft_format or card.criteria_version != CRITERIA_VERSION \
            or card.kind != "collection" or not card.card_id:
        raise NotAFinishedCard(f"{path}: not a finished collection card")
    return card


def sha256_of(path):
    """Return the sha256 of a file's bytes, read a megabyte at a time."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def measure_dataset(data_file, card_path, output_root, separator=",", batch_size=None,
                    values_tracked=DEFAULT_VALUES_TRACKED, values_shown=CODED_MAX_VALUES,
                    checkpoint_every=1_000_000, stage_locally=False, staging_parent=None,
                    aidrin=DEFAULT_AIDRIN_COMMAND):
    """Read data_file in full into <output_root>/<STEM>/; return dataset.json's content."""
    card = read_card(card_path)
    # AIDRIN runs in the work directory, and only after the full read: resolve it now.
    aidrin = aidrin and find_aidrin(aidrin)
    data_file = Path(data_file).resolve()
    output = Path(output_root) / dataset_stem(data_file)
    settings = {"separator": separator, "preview_rows": None, "batch_size": batch_size,
                "values_tracked": values_tracked, "values_shown": values_shown,
                "skip_identifier_check": False}
    scan = Scan(data_file.parent, output, settings, output / CHECKPOINT_DIRECTORY_NAME,
                checkpoint_every)
    started_at = now_text()
    outcome = measure_files([data_file], scan, 1, staging_parent, stage_locally)[0]
    record = {
        "card": {"path": str(Path(card_path).resolve()), "id": card.card_id,
                 "version": card.version, "url": card.url,
                 "sha256": sha256_of(card_path), "file_name": Path(card_path).name},
        "file": {"path": str(data_file), "name": data_file.name,
                 "size_in_bytes": data_file.stat().st_size, "sha256": sha256_of(data_file)},
        "measured_by": GENERATED_BY,
        "started_at": started_at,
        "finished_at": now_text(),
        "outcome": outcome,
    }
    if outcome["ok"]:
        measured = json.loads((output / outcome["measured"]).read_text(encoding="utf-8"))
        record["mismatch"] = mismatch(card, measured)
        if aidrin:
            record["readiness"] = readiness(
                data_file, card.aidrin_roles, card.guidance,
                outcome["rows_read"], record["file"]["sha256"], output / "aidrin", aidrin)
    # The mismatch and readiness are model objects: written in the model's field names.
    write_atomically(output / DATASET_NAME, json.dumps(record, indent=1, default=dataclasses.asdict))
    if outcome["ok"]:
        stem = output.name
        draft, markdown = dfdc_files(card, record, measured)
        write_atomically(output / f"{stem}{card_suffix(DFDC_DRAFT)}", draft)
        write_atomically(output / f"{stem}{DFDC_DRAFT_MARKDOWN_SUFFIX}", markdown)
        scan.checkpoints().clear()
    return record
