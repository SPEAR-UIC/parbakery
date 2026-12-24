"""parbake_v2/readiness.py - AIDRIN readiness metrics for one dataset, with its card's roles

Every metric AIDRIN offers gets an entry: computed, failed, or not applicable (AIR-01 to AIR-07, AIR-10).

Authors: Melanie Cornelius
"""

import bz2
import gzip
import lzma
import operator
import os
import shutil
from pathlib import Path

from cardformat import model
from enrich import GROUPS, UNSUPPORTED, aidrin_version, expand, is_empty, read_results, run_group, write_configs

COMPARE = {">=": operator.ge, "<=": operator.le, ">": operator.gt, "<": operator.lt}
OPENERS = {".gz": gzip.open, ".bz2": bz2.open, ".xz": lzma.open}


class AidrinNotFound(LookupError):
    """The aidrin command is not a program that can be run."""


def find_aidrin(command):
    """Return command as an absolute path; raise AidrinNotFound if it cannot be run."""
    found = shutil.which(command)
    if found is None:
        raise AidrinNotFound(f"aidrin not found: {command} (give --aidrin PATH, or --no-aidrin)")
    return os.path.abspath(found)


# The one number a threshold compares, as a key path into AIDRIN 2026.10.1's result.
# A path ending at per-column values takes the worst (largest) column.
HEADLINES = {
    "completeness": ("Overall Completeness",),
    "duplicity": ("Duplicity scores", "Overall duplicity of the dataset"),
    "outliers": ("Outlier scores",),
    "constant-feature-count": ("Constant feature count",),
    "max-pairwise-correlation": ("Max Pairwise Correlation",),
    "skewness": ("Max Absolute Skewness",),
    "kurtosis": ("Max Absolute Excess Kurtosis",),
    "k-anonymity": ("k-Value",),
    "entropy-risk": ("Entropy-Value",),
    "l-diversity": ("l-Value",),
    "t-closeness": ("t-Value",),
    "row-level-completeness": ("Row-Level Completeness (%)",),
    "duplicity-by-features": ("Duplicate percentage",),
    "feature-coverage-ratio": ("Feature Coverage Ratio (%)",),
    "temporal-completeness": ("Temporal Completeness (%)",),
    "class-imbalance": ("Imbalance degree", "Imbalance Degree score"),
    "multiple-attribute-risk": ("Dataset Risk Score",),
}

# Result keys that list rows or host paths; the card leaves the data's system, so they stay behind.
ROW_LEVEL = {
    "duplicity-by-features": ("Duplicate groups",),
    "file-reference-validation": ("Invalid references", "File metadata", "Errors"),
}


def without_rows(metric, payload):
    """Return payload without the keys that carry row values or paths."""
    if not isinstance(payload, dict):
        return payload
    return {key: value for key, value in payload.items() if key not in ROW_LEVEL.get(metric, ())}


def is_number(value):
    """Return whether value is a real number, not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def headline(metric, payload):
    """Return the single number thresholds compare for a metric's result, or None."""
    if is_number(payload):
        return payload
    if metric not in HEADLINES:
        return None
    value = payload
    for key in HEADLINES[metric]:
        value = value.get(key) if isinstance(value, dict) else None
    if isinstance(value, dict):
        numbers = [each for each in value.values() if is_number(each)]
        return max(numbers) if numbers else None
    return value if is_number(value) else None


def threshold_result(metric, value, guidance):
    """Return within, outside, not set, or not a single number, for a headline value."""
    guide = next((each for each in guidance if each.metric == metric), None)
    if guide is None or guide.comparison is None:
        return "not set"
    if not is_number(value):
        return "not a single number"
    passed = COMPARE[guide.comparison](value, guide.threshold)
    return "within" if passed else "outside"


def plain_copy(csv_path, work_directory):
    """Return (a path AIDRIN can read, whether it is a decompressed copy in work_directory)."""
    # AIDRIN 2026.10.1 reads no compressed files.
    opener = OPENERS.get(Path(csv_path).suffix)
    if opener is None:
        return Path(csv_path), False
    work_directory.mkdir(parents=True, exist_ok=True)
    copy = work_directory / Path(csv_path).with_suffix("").name
    with opener(csv_path, "rb") as source, open(copy, "wb") as target:
        shutil.copyfileobj(source, target)
    return copy, True


def run_groups(csv_path, roles, work_directory, command):
    """Run every group the roles allow; return {group: (status, results or {})}."""
    # AIDRIN runs in work_directory, so every path it is given must be absolute.
    csv_path, work_directory = Path(csv_path).resolve(), Path(work_directory).resolve()
    groups = expand(roles)
    configs = write_configs(work_directory, csv_path, groups)
    outcomes = {}
    for name, _, _ in groups:
        result_path = work_directory / f"{name}.results.json"
        status = run_group(command, configs[name], result_path, work_directory)
        outcomes[name] = (status, read_results(result_path) or {})
    return outcomes


def readiness(csv_path, roles, guidance, rows_read, file_sha256, work_directory, command):
    """Return one model.Metric per metric AIDRIN offers, for one file."""
    tool = model.Program(name="AIDRIN", version=aidrin_version(command))
    readable, decompressed = plain_copy(csv_path, work_directory)
    try:
        outcomes = run_groups(readable, roles, work_directory, command)
    finally:
        if decompressed:
            readable.unlink(missing_ok=True)
    via = "decompressed copy of the released file" if decompressed else None
    entries = [model.Metric(name=metric, group="unsupported", status="not applicable", reason=reason)
               for metric, reason in UNSUPPORTED.items()]
    for group, rules in GROUPS.items():
        for metric, needs in rules["metrics"].items():
            entry = model.Metric(name=metric, group=group)
            missing = sorted(role for role in needs.get("needs", {}).values()
                             if is_empty(roles.get(role)))
            results = outcomes.get(group, (None, {}))[1]
            # AIDRIN keys results with underscores (k_anonymity); either spelling is read.
            payload = without_rows(metric, results.get(metric, results.get(metric.replace("-", "_"))))
            if missing:
                entry.status, entry.reason = "not applicable", f"needs role(s): {', '.join(missing)}"
            elif payload is None or (isinstance(payload, dict) and "Error" in payload):
                reason = payload["Error"] if payload else outcomes.get(group, ("not run",))[0]
                entry.status, entry.reason = "failed", str(reason)[:300]
            else:
                entry.status, entry.value, entry.headline = "computed", payload, headline(metric, payload)
                entry.read_mode, entry.rows_read, entry.read_via = "full", rows_read, via
                entry.tool, entry.file_sha256 = tool, file_sha256
                entry.threshold_result = threshold_result(metric, entry.headline, guidance)
            entries.append(entry)
    return entries
