"""Copying a file to local disk before reading it (--batch-local-copies).

On Lustre and similar, opening a file costs a metadata round trip, and a run
over many files spends most of its time waiting. Each worker copies its own
file, reads the copy and deletes it, so there are never more copies, or
readers on the shared filesystem, than workers.
"""

import os
import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import gettempdir, mkdtemp

from settings import STAGING_PREFIX


def staging_location(parent=None):
    """Where copies will go, for saying so before a run."""
    return parent or os.environ.get("TMPDIR") or gettempdir()


class StagingArea:
    """The run's copy directory. Made and removed by the parent, since a
    worker killed mid-copy cannot clean up after itself."""

    def __init__(self, parent=None):
        self.parent = parent
        self.root = None

    def __enter__(self):
        if self.parent is not None:
            Path(self.parent).mkdir(parents=True, exist_ok=True)
        # dir=None lets mkdtemp honour $TMPDIR, usually node-local storage.
        self.root = Path(mkdtemp(prefix=STAGING_PREFIX, dir=self.parent))
        return self

    def __exit__(self, *_):
        if self.root is not None:
            shutil.rmtree(self.root, ignore_errors=True)
            self.root = None
        return False


@contextmanager
def staged_copy(root, original):
    """Yield (path to read, copy problem) for `original`, copied into `root`.

    With no root, or when the copy fails, the original itself is yielded: a
    failed copy should cost time, not results. The copy keeps its name, in a
    directory of its own, because outputs are named after the file.
    """
    original = Path(original)
    if root is None:
        yield original, None
        return
    holding = Path(mkdtemp(dir=root))
    try:
        destination = holding / original.name
        try:
            # copy2 keeps size and mtime, which checkpoints fingerprint.
            shutil.copy2(original, destination)
        except Exception as problem:
            yield original, problem
        else:
            yield destination, None
    finally:
        shutil.rmtree(holding, ignore_errors=True)
