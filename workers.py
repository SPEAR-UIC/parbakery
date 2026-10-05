"""One worker process per file, with progress drawn by the parent.

Workers never print. They put messages on a queue and the parent folds them
into the display:

    ("copying",  name, 0,        0.0)      copying to local disk
    ("estimate", name, rows,     0.0)      expected row count, for the bar
    ("start",    name, 0,        0.0)
    ("progress", name, rows,     seconds)
    ("finished", name, fields,   0.0)      fields: keyword arguments for
                                           ProgressDisplay.update()

Standard library only, so a worker that imports this does not pull in pandas.
"""

import multiprocessing
import os
import queue
import time
from concurrent.futures import ProcessPoolExecutor

from settings import DEFAULT_WORKER_LIMIT, POLL_SECONDS


def worker_count(requested, file_count):
    """Never more workers than files: an idle worker still costs a Python."""
    if requested is None:
        requested = min(DEFAULT_WORKER_LIMIT, os.cpu_count() or 1)
    return max(1, min(requested, file_count))


def pool_context():
    # forkserver, not fork: forking a process that has threads can deadlock.
    try:
        return multiprocessing.get_context("forkserver")
    except ValueError:
        return multiprocessing.get_context("spawn")


def describe_error(problem):
    return f"{type(problem).__name__}: {problem}"


def send(messages, name, kind, payload=0, seconds=0.0):
    messages.put((kind, name, payload, seconds))


def apply(display, message):
    """Fold one worker message into the display."""
    kind, name, payload, seconds = message
    if kind == "copying":
        display.update(name, state="copying")
    elif kind == "estimate":
        display.update(name, estimated_rows=payload)
    elif kind == "start":
        display.update(name, state="reading")
    elif kind == "progress":
        display.update(name, state="reading", rows_read=payload, seconds=seconds)
    elif kind == "finished":
        display.update(name, **payload)


def drain(messages, display):
    while True:
        try:
            apply(display, messages.get_nowait())
        except queue.Empty:
            return


def run_pool(work, jobs, workers, display, on_done=None):
    """Run work(job, messages) for each job, `workers` at a time.

    on_done(job, future) runs in the parent as each job finishes, after that
    job's messages have been drawn. Returns the futures in job order.
    """
    context = pool_context()
    with context.Manager() as manager:
        messages = manager.Queue()
        with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
            futures = [pool.submit(work, job, messages) for job in jobs]
            pending = dict(zip(futures, jobs))
            while pending:
                finished = [future for future in pending if future.done()]
                # Drained after looking: a finished job's last messages are
                # already queued, and read later would mark it running again.
                drain(messages, display)
                for future in finished:
                    job = pending.pop(future)
                    if on_done is not None:
                        on_done(job, future)
                display.draw()
                time.sleep(POLL_SECONDS)
    return futures
