#!/usr/bin/env python3
"""Reduce unique_extractor.py's output to each value once.

    python3 utilities/dedupe_values.py usernames.csv --out usernames_unique.csv

Reads the one-column CSV, keeps each value once, and writes them sorted, in
the same format. Without --out the values go to stdout.

Read with the csv module rather than `sort -u`, because a value can hold a
newline, and line tools would split it in two. Every distinct value is held
in memory at once.
"""

import argparse
import csv
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("values_csv", help="a file written by unique_extractor.py")
    parser.add_argument("--out", help="where to write the distinct values (default: stdout)")
    arguments = parser.parse_args()

    with open(arguments.values_csv, newline="", encoding="utf-8") as source:
        reader = csv.reader(source)
        header = next(reader)
        rows_read = 0
        values = set()
        for row in reader:
            values.add(row[0])
            rows_read += 1

    if arguments.out:
        output = open(arguments.out, "w", newline="", encoding="utf-8")
    else:
        output = sys.stdout
    writer = csv.writer(output)
    writer.writerow(header)
    writer.writerows([value] for value in sorted(values))
    if arguments.out:
        output.close()

    # To stderr, so it never mixes into values written to stdout.
    print(f"{rows_read:,} value(s) read, {len(values):,} distinct", file=sys.stderr)


if __name__ == "__main__":
    main()
