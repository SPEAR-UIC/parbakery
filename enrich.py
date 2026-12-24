"""parbake_v2/enrich.py - AIDRIN through its command line: configs, runs, results

parbake never imports AIDRIN (Flask, Celery, a newer Python); every call is a subprocess.

Authors: Melanie Cornelius
"""

import json
import shutil
import subprocess
from pathlib import Path

from settings import ENRICH_TIMEOUT_SECONDS, VERSION_TIMEOUT_SECONDS

# A batch config applies every key to every metric in it, and metrics disagree on
# what "columns" means, so each group gets its own config.
# Each metric maps AIDRIN config keys to roles: every "needs" role must be set
# for the metric to run; "optional" roles are passed when set.
# A key HeadlessConfig does not define fails its whole group, so a metric whose
# arguments the batch interface cannot carry is left out: see UNSUPPORTED.

GROUPS = {
    "quality_baseline": {
        "metrics": {
            "completeness": {},
            "duplicity": {},
            "outliers": {},
        },
    },
    "quality_focused": {
        "metrics": {
            "row-level-completeness": {"needs": {"required-columns": "required_columns"}},
            "duplicity-by-features": {"needs": {"duplicate-columns": "duplicate_columns"}},
            # Required arguments as of AIDRIN 2026.10.1 (aidrin list).
            "feature-coverage-ratio": {"needs": {"threshold": "threshold"}},
            "temporal-completeness": {"needs": {"timestamp-column": "timestamp_column",
                                                "frequency": "frequency"}},
            "null-count-trend": {"needs": {"batch-column": "batch_column",
                                           "target-columns": "target_columns"}},
            "file-reference-validation": {"needs": {"path-targets": "path_targets"},
                                          "optional": {"base-dir": "base_dir"}},
        },
    },
    # No arguments, so no roles: these run on every file.
    "data_structure": {
        "metrics": {
            # Reports every variable unresolved with no sidecar, which is the useful answer.
            "variable-unit-validation": {"optional": {"unit-metadata-file": "unit_metadata_file"}},
            "constant-feature-count": {},
            "max-pairwise-correlation": {},
            "skewness": {},
            "kurtosis": {},
        },
    },
    "impact": {
        "metrics": {
            "correlations": {"needs": {"columns": "correlation_columns"}},
            "feature-relevance": {"needs": {"target-column": "target_column",
                                            "categorical-columns": "categorical_columns",
                                            "numerical-columns": "numerical_columns"}},
        },
    },
    "fairness": {
        "metrics": {
            "class-imbalance": {"needs": {"target-column": "target_column"},
                                "optional": {"distance-metric": "distance_metric"}},
            "statistical-rates": {"needs": {"target-column": "target_column",
                                            "sensitive-attribute-column": "sensitive_attribute_column"}},
            "representation-rate": {"needs": {"columns": "representation_columns"}},
        },
    },
    "governance_anonymity": {
        "metrics": {
            "k-anonymity": {"needs": {"quasi-identifiers": "quasi_identifiers"}},
            "entropy-risk": {"needs": {"quasi-identifiers": "quasi_identifiers"}},
            "l-diversity": {"needs": {"quasi-identifiers": "quasi_identifiers",
                                      "sensitive-column": "sensitive_column"}},
            "t-closeness": {"needs": {"quasi-identifiers": "quasi_identifiers",
                                      "sensitive-column": "sensitive_column"}},
        },
    },
    "governance_risk": {
        "metrics": {
            "single-attribute-risk": {"needs": {"id-column": "id_column",
                                                "eval-columns": "risk_columns"}},
            "multiple-attribute-risk": {"needs": {"id-column": "id_column",
                                                  "eval-columns": "risk_columns"}},
        },
    },
    "governance_hipaa": {
        "metrics": {
            "hipaa-compliance": {"needs": {"columns": "hipaa_columns"}},
        },
    },
    "privacy_dp": {
        # Writes ./noisy/noisy_data.csv; groups run in a scratch directory.
        "metrics": {
            "differential-privacy": {"needs": {"columns": "dp_columns", "epsilon": "epsilon"}},
        },
    },
}

# AIDRIN 2026.10.1 offers these, but no HeadlessConfig field carries their
# arguments, so they can only be run one file at a time from the command line.
UNSUPPORTED = {"outliers-custom": "rules-json is not a batch config key"}


def is_empty(value):
    """Return whether a profile role is unset."""
    return value is None or value == "" or value == []


def expand(roles):
    """Return [(group, [metrics], {config keys})] for every group with a runnable metric."""
    chosen = []
    for name, group in GROUPS.items():
        metrics, keys = [], {}
        for metric, rules in group["metrics"].items():
            needs = rules.get("needs", {})
            if any(is_empty(roles.get(role)) for role in needs.values()):
                continue
            keys.update({key: roles[role] for key, role in needs.items()})
            for key, role in rules.get("optional", {}).items():
                if not is_empty(roles.get(role)):
                    keys[key] = roles[role]
            metrics.append(metric)
        if metrics:
            chosen.append((name, metrics, keys))
    return chosen


def aidrin_version(command):
    """Return AIDRIN's version, or None; never raises."""
    # AIDRIN 2026.10.1 has no --version: fall back to the package metadata.
    found = shutil.which(command)
    asks = [[command, "--version"]]
    if found:
        python = Path(found).resolve().parent / "python"
        asks.append([str(python), "-c",
                     "import importlib.metadata as m; print('aidrin', m.version('aidrin'))"])
    for ask in asks:
        try:
            finished = subprocess.run(ask, capture_output=True, text=True,
                                      timeout=VERSION_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError):
            continue
        if finished.returncode == 0 and finished.stdout.strip():
            return finished.stdout.strip()
    return None


def write_configs(config_directory, csv_path, groups):
    """Write one batch config per group; return {group: config path}."""
    config_directory.mkdir(parents=True, exist_ok=True)
    written = {}
    for name, metrics, keys in groups:
        config = {"file-path": str(csv_path), "metrics": metrics,
                  "save-images": False, **keys}
        path = config_directory / f"{name}.json"
        with path.open("w", encoding="utf-8") as handle:
            json.dump(config, handle, indent=2)
        written[name] = path
    return written


def read_results(result_path):
    """Return the parsed AIDRIN JSON for one group, or None."""
    try:
        return json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run_group(command, config_path, result_path, work_directory):
    """Run one batch config in work_directory; return its status line."""
    command_line = [command, "batch", str(config_path), "-o", str(result_path)]
    try:
        finished = subprocess.run(command_line, capture_output=True, text=True,
                                  cwd=work_directory, timeout=ENRICH_TIMEOUT_SECONDS)
    except FileNotFoundError:
        return "aidrin not found"
    except subprocess.TimeoutExpired:
        return f"timed out after {ENRICH_TIMEOUT_SECONDS} s"
    except OSError as problem:
        return f"could not run: {problem}"

    results = read_results(result_path)
    if results is None:
        last = (finished.stderr or finished.stdout or "").strip().splitlines()
        detail = f": {last[-1][:200]}" if last else ""
        return f"no result written (exit {finished.returncode}{detail})"
    # A failed metric is an "Error" key beside the successes, not a bad exit.
    failed = sum(isinstance(payload, dict) and "Error" in payload for payload in results.values())
    if finished.returncode == 0 and not failed:
        return "ok"
    return f"{failed} metric(s) reported errors (exit {finished.returncode})"
