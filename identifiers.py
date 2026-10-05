"""Looking for data that has not been anonymised, during the normal read.

An ALCF username always contains letters; an anonymised id is all digits.
Columns are looked at when their name suggests an identity or their values
look like paths, which can carry a username. This says where to look; it
never says a file is safe to share.
"""

from settings import COLUMN_NAMES_TO_WATCH, PATH_PROBE_VALUES

# Verdict text is stored in Croissants and matched by names_worth_checking.
HOLDS_PATHS = "holds paths -- a path can carry a username inside it"
ALL_DIGITS = "all digits -- consistent with an anonymised id"
HAS_LETTERS = "contains letters -- NOT consistent with an anonymised id"


def names_worth_checking(columns_of_concern):
    """Columns with letters or paths. All-digit columns are listed, not flagged."""
    return [entry["column_name"] for entry in columns_of_concern
            if "NOT consistent" in entry["verdict"] or "path" in entry["verdict"]]


def watched_words(column_name):
    lowered = column_name.lower()
    return [word for word in COLUMN_NAMES_TO_WATCH if word in lowered]


def looks_like_paths(values):
    # A peek, not a scan: asked of every column of every batch.
    return bool(values.head(PATH_PROBE_VALUES).str.startswith("/").any())


class IdentifierCheck:

    def __init__(self):
        self.shapes = {}

    def check_batch(self, column_name, values):
        filled_in = values[values != ""]
        if filled_in.empty:
            return
        words = watched_words(column_name)
        # Skipping every other column is most of why this is cheap.
        if not words and not looks_like_paths(filled_in):
            return
        shape = self.shapes.setdefault(column_name, {
            "values_seen": 0,
            "all_digit_values": 0,
            "path_like_values": 0,
            "watched_by_name": bool(words),
            "matched_words": words,
            "example": filled_in.iloc[0],
        })
        shape["values_seen"] += len(filled_in)
        shape["all_digit_values"] += int(filled_in.str.isdigit().sum())
        shape["path_like_values"] += int(filled_in.str.startswith("/").sum())

    def state(self):
        # Checkpointed with the columns, or a resumed read misjudges the rows
        # it skipped.
        return {name: dict(shape) for name, shape in self.shapes.items()}

    def restore(self, state):
        self.shapes = {name: dict(shape) for name, shape in state.items()}

    def columns_of_concern(self):
        results = []
        for column_name, shape in sorted(self.shapes.items()):
            seen = shape["values_seen"]
            digit_share = shape["all_digit_values"] / seen if seen else 0
            path_share = shape["path_like_values"] / seen if seen else 0
            if path_share > 0:
                verdict = HOLDS_PATHS
            elif seen and shape["all_digit_values"] == seen:
                verdict = ALL_DIGITS
            else:
                verdict = HAS_LETTERS
            results.append({
                "column_name": column_name,
                "watched_by_name": shape["watched_by_name"],
                "matched_words": shape["matched_words"],
                "all_digit_share": round(digit_share, 4),
                "path_like_share": round(path_share, 4),
                "verdict": verdict,
                "example": shape["example"],
            })
        return results
