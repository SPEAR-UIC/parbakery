#!/usr/bin/env python3
"""Progress display for a run that works on several files at once.

One line per file, redrawn in place:

    [1/4] POLARIS_20220809_20221231.csv  [##########----------]  52%   20,480 rows   0.8s
    [2/4] aurora_dim_job_comp_2026-01.csv  [####################] done   31,108 rows   0.4s
    [3/4] id_mapping.csv                   waiting

Redrawing in place needs a terminal; with a file or pipe instead, the same
information is printed as ordinary lines.

Also holds the resource line: memory held and cores busy across the whole
process tree, via psutil (an earlier version parsed /proc by hand; psutil does
it better, including the forkserver's grandchildren).
"""

import os
import shutil
import sys
import time

import psutil

from reporting import describe_bytes, describe_seconds, truncate_end, truncate_start

BAR_WIDTH = 20
FILLED = "#"
EMPTY = "-"

# The display redraws at most every REDRAW_SECONDS; the resource line refreshes
# on its own, slower clock, since reading every worker's CPU and memory is far
# more expensive than re-rendering text.
REDRAW_SECONDS = 0.2
REFRESH_SECONDS = 5.0
RESOURCE_SECONDS = REFRESH_SECONDS       # the name the display has always used

# The least of a trailing field worth showing when a line has to be cut; less
# than this and the field is dropped rather than ending in a stub.
SHORTEST_CUT_FIELD = 8


def fit_line(line, limit):
    """A display line cut to `limit` characters, at a field boundary where possible.

    Fields are separated by at least two spaces; a cut between fields ends the
    line at the last whole one. A cut inside the last field gets an ellipsis if
    enough of it still shows, and is dropped otherwise.
    """
    if len(line) <= limit:
        return line
    cut = line[:limit]
    # Only a run of two spaces is a field boundary; a single space is inside a field.
    around = line[max(0, limit - 1): limit + 1]
    if around == "  " or line[limit: limit + 2] == "  " or cut.endswith("  "):
        return cut.rstrip()
    boundary = cut.rfind("  ")
    if boundary < 0:
        return truncate_end(line, limit)
    if len(cut) - (boundary + 2) >= SHORTEST_CUT_FIELD:
        return line[: limit - 1] + "…"
    return cut[:boundary].rstrip()


def render_bar(fraction, width=BAR_WIDTH):
    """A text progress bar. `fraction` is 0.0 to 1.0, or None if unknown."""
    if fraction is None:
        return "?" * width
    fraction = max(0.0, min(1.0, fraction))
    filled = round(fraction * width)
    return FILLED * filled + EMPTY * (width - filled)


# What each abbreviated word in the display means, spelled out once.
DISPLAY_KEY = (
    "rows      rows checked",
    "cols      columns checked",
    "time      time elapsed",
    "constant  flagged columns holding the same value 99%+ of the time",
    "check     flagged for an anonymity check",
)

# Only shown when files are being copied to local disk first.
STAGING_KEY = ("copying   being copied to local disk, not yet read",)


def print_key(say=print, staging=False):
    """Say what each word in the display means."""
    say("  key")
    for line in DISPLAY_KEY + (STAGING_KEY if staging else ()):
        say(f"    {line}")


# --- what the run is costing right now ----------------------------------------

TOTAL_CORES = psutil.cpu_count() or 1


def process_tree(root_pid=None):
    """This process and every process descended from it.

    Descendants, not just children: the workers are grandchildren, started
    through the forkserver, and walking one level missed all of them.
    """
    try:
        root = psutil.Process(root_pid or os.getpid())
        return [root] + root.children(recursive=True)
    except psutil.Error:
        return []


class ResourceMonitor:
    """Memory held and cores busy, across the whole process tree.

    CPU is reported as cores busy, not time used: time only ever goes up, while
    cores busy shows whether the workers are reading or waiting. A rate needs
    two samples, which is why this is a class.
    """

    def __init__(self, root_pid=None):
        self.root_pid = root_pid
        # pid -> CPU seconds at last sighting, kept per process so an exiting
        # worker cannot make the next rate negative.
        self._cpu_by_pid = {}
        self._sampled_at = None
        self._cpu_total = 0

    def sample(self):
        """Memory in use, cores busy, and how many processes are running."""
        processes = process_tree(self.root_pid)
        memory = 0

        for process in processes:
            try:
                memory += process.memory_info().rss
                times = process.cpu_times()
                self._cpu_by_pid[process.pid] = times.user + times.system
            except psutil.Error:
                continue        # it finished while we were looking

        now = time.monotonic()
        cpu_total = sum(self._cpu_by_pid.values())

        cores_busy = None
        if self._sampled_at is not None:
            elapsed = now - self._sampled_at
            if elapsed > 0:
                cores_busy = (cpu_total - self._cpu_total) / elapsed

        self._sampled_at = now
        self._cpu_total = cpu_total

        return {
            "processes": len(processes),
            "memory_bytes": memory,
            "cores_busy": cores_busy,       # None until there are two samples
        }

    def line(self, workers=None):
        """One line: workers running, memory held, cores busy.

        The worker count is passed in rather than counted from the tree: the
        tree also holds the forkserver and the manager, which are not workers.
        """
        reading = self.sample()

        workers_text = (f"{workers} worker(s)" if workers is not None
                        else f"{reading['processes']} process(es)")

        busy = reading["cores_busy"]
        cpu_text = "  ?  " if busy is None else f"{busy:.1f}"

        return (f"  {workers_text}"
                f"  |  {describe_bytes(reading['memory_bytes'])} in use"
                f"  |  {cpu_text} of {TOTAL_CORES} cores busy")


# --- the display itself -------------------------------------------------------

class FileProgress:
    """What we know about one file's progress."""

    def __init__(self, name, estimated_rows=None):
        self.name = name
        self.estimated_rows = estimated_rows
        self.rows_read = 0
        self.seconds = 0.0          # what the worker reported, once it finishes
        self.started_at = None      # our own clock, for the time in between
        self.state = "waiting"      # waiting | copying | reading | done | failed
        self.finished_at = None     # our clock again, to show recent completions
        self.note = ""              # a short summary once it has finished
        self.reported = False       # used when we cannot redraw, to print once

    @property
    def elapsed(self):
        """How long this file has been going.

        Timed here, not from the worker's messages: those only arrive when a
        batch finishes, so a display driven by them sits frozen on a slow file.
        """
        if self.state in ("done", "failed"):
            return self.seconds
        if self.started_at is None:
            return 0.0
        return time.monotonic() - self.started_at

    @property
    def fraction(self):
        """How far through, or None when we cannot tell."""
        if self.state == "done":
            return 1.0
        if not self.estimated_rows:
            return None
        return min(self.rows_read / self.estimated_rows, 1.0)

    def line(self, index, total, name_width):
        """One line of the display."""
        label = f"[{index}/{total}] {truncate_start(self.name, name_width):<{name_width}}"

        if self.state in ("waiting", "copying"):
            return f"  {label}  {'':<{BAR_WIDTH}}   {self.state}"

        bar = render_bar(self.fraction)
        if self.state == "failed":
            return f"  {label}  [{bar}]  FAILED  {self.note}"

        if self.state == "done":
            return (f"  {label}  [{bar}]   done  {self.rows_read:>12,} rows"
                    f"  {describe_seconds(self.elapsed):>6}  {self.note}")

        # Still reading. Without an estimate there is no percentage, but the
        # row count so far is still worth showing.
        if self.fraction is None:
            share = "  ?  "
        else:
            share = f"{self.fraction:>4.0%}"
        return (f"  {label}  [{bar}]  {share}  {self.rows_read:>12,} rows"
                f"  {describe_seconds(self.elapsed):>6}")


class ProgressDisplay:
    """Draws one line per file, in place when the terminal allows it."""

    def __init__(self, names, estimated_rows=None, stream=None,
                 show_resources=True, workers=None):
        self.stream = stream or sys.stderr
        self.show_resources = show_resources
        self.workers = workers
        self.monitor = ResourceMonitor() if show_resources else None
        self.resource_text = ""
        self.resources_read_at = 0.0
        self.can_redraw = hasattr(self.stream, "isatty") and self.stream.isatty()
        self.files = [
            FileProgress(name, (estimated_rows or {}).get(name)) for name in names
        ]
        self.by_name = {progress.name: progress for progress in self.files}
        self.lines_drawn = 0
        self.last_drawn_at = 0.0

        self.longest_name = max((len(name) for name in names), default=20)
        self.columns = shutil.get_terminal_size((100, 24)).columns
        self.name_width = self.fit_names(self.columns)

    def fit_names(self, columns):
        """How wide the file name can be so a line fits in this many columns.

        Measured from a real line rather than assumed: a line wider than the
        terminal wraps, the cursor then lands wrong on the next redraw, and
        every frame leaves a copy of the last one behind.
        """
        total = len(self.files)
        fixed = 0
        for state in ("reading", "done"):      # a finished line is the longer
            sample = FileProgress("", estimated_rows=1)
            sample.state = state
            fixed = max(fixed, len(sample.line(total, total, 0)))
        return max(12, min(self.longest_name, columns - 1 - fixed))

    def update(self, name, **changes):
        """Record what a worker told us. Does not draw."""
        progress = self.by_name.get(name)
        if progress is None:
            return
        if changes.get("state") == "reading" and progress.started_at is None:
            progress.started_at = time.monotonic()
        if changes.get("state") in ("done", "failed") and progress.finished_at is None:
            progress.finished_at = time.monotonic()
        for field, value in changes.items():
            setattr(progress, field, value)

    def summary_line(self):
        """One line accounting for every file, for when they cannot all be shown."""
        counts = {}
        for progress in self.files:
            counts[progress.state] = counts.get(progress.state, 0) + 1

        # Only states that apply: "0 failed" on a healthy run is noise.
        parts = []
        for state in ("done", "failed", "copying", "reading", "waiting"):
            if counts.get(state):
                parts.append(f"{counts[state]:,} {state}")
        return f"  {len(self.files):,} files: " + (", ".join(parts) or "starting")

    def window_of_file_lines(self, room):
        """At most `room` lines, showing the files that are actually moving.

        A window picked by position lets one slow file near the top pin the
        screen. Active files are picked out wherever they sit; each line
        carries its own [n/total], so gaps read fine. Leftover room goes to
        whatever finished most recently.
        """
        if room <= 0:
            return []
        total = len(self.files)

        active = [position for position, progress in enumerate(self.files)
                  if progress.state in ("reading", "copying")]
        not_shown = max(0, len(active) - room)
        shown = set(active[:room])

        spare = room - len(shown)
        if spare > 0:
            finished = sorted(
                (position for position, progress in enumerate(self.files)
                 if progress.finished_at is not None),
                key=lambda position: self.files[position].finished_at,
            )
            shown.update(finished[-spare:])

        # Before anything has started there is nothing moving; show the first up.
        if not shown:
            shown = set(range(min(room, total)))

        drawn = [self.files[position].line(position + 1, total, self.name_width)
                 for position in sorted(shown)]
        if not_shown:
            drawn[-1] = f"  ... and {not_shown:,} more being read"
        return drawn

    def draw(self, force=False):
        """Redraw, at most every REDRAW_SECONDS unless forced."""
        now = time.monotonic()
        if not force and now - self.last_drawn_at < REDRAW_SECONDS:
            return
        self.last_drawn_at = now

        lines = []
        if self.show_resources:
            if now - self.resources_read_at >= RESOURCE_SECONDS or not self.resource_text:
                self.resource_text = self.monitor.line(workers=self.workers)
                self.resources_read_at = now
            lines.append(self.resource_text)
            lines.append("")

        if self.can_redraw:
            # A window can be resized mid-run, so its size is read every frame.
            columns = shutil.get_terminal_size((100, 24)).columns
            if columns != self.columns:
                self.columns = columns
                self.name_width = self.fit_names(columns)

            # The cursor cannot travel above the top of the screen, so a frame
            # taller than the terminal scrolls the whole display away. One row
            # is left spare for the cursor to rest on.
            height = shutil.get_terminal_size((100, 24)).lines
            room = max(1, height - len(lines) - 1)
        else:
            room = len(self.files)

        if room >= len(self.files):
            lines += [
                progress.line(number, len(self.files), self.name_width)
                for number, progress in enumerate(self.files, start=1)
            ]
        else:
            # More files than screen: a count stands in for the ones not shown,
            # so nothing disappears silently. The index has every file anyway.
            lines.append(self.summary_line())
            lines += self.window_of_file_lines(room - 1)

        if self.can_redraw:
            # Cut to one short of the width so no line wraps and the cursor
            # movement below always lands back on the first line.
            lines = [fit_line(line, self.columns - 1) for line in lines]

            # Each line is written over the last frame's, clearing only to its
            # right; anything below the new frame is cleared at the end.
            # (Clearing the whole area first made the screen flicker blank.)
            frame = []
            if self.lines_drawn:
                frame.append(f"\033[{self.lines_drawn}A")
            frame += [f"\r{line}\033[K\n" for line in lines]
            frame.append("\033[J")
            self.stream.write("".join(frame))
            self.lines_drawn = len(lines)
        else:
            # Not a terminal: say something once per file, when it finishes.
            for progress in self.files:
                if progress.state in ("done", "failed") and not progress.reported:
                    self.stream.write(progress.line(
                        self.files.index(progress) + 1, len(self.files), self.name_width
                    ) + "\n")
                    progress.reported = True
        self.stream.flush()

    def finish(self):
        """Draw one last time, so the final state is what stays on screen."""
        self.draw(force=True)
