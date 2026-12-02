"""Reads a failover.log written by watch.sh and reports availability.

Usage: python scripts/failover-gap.py failover.log
The gap is measured from the last 200 before a failure to the first 200 after it.
"""
import sys
from datetime import datetime


def parse(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) != 2:
                continue
            rows.append((datetime.strptime(parts[0], "%H:%M:%S.%f"), parts[1]))
    return rows


def main(path):
    rows = parse(path)
    total = len(rows)
    ok = sum(1 for _, code in rows if code == "200")
    failed = [(t, c) for t, c in rows if c != "200"]

    longest = 0.0
    last_ok = None
    in_gap = False
    for t, code in rows:
        if code == "200":
            if in_gap and last_ok is not None:
                longest = max(longest, (t - last_ok).total_seconds())
            in_gap = False
            last_ok = t
        else:
            in_gap = True

    print(f"requests: {total}, HTTP 200: {ok}, failed: {len(failed)}")
    if total > 1:
        # The real check interval limits how short a gap we can see.
        steps = [(b[0] - a[0]).total_seconds() for a, b in zip(rows, rows[1:])]
        print(f"check interval: avg {sum(steps) / len(steps):.2f} s, max {max(steps):.2f} s, "
              f"covering {(rows[-1][0] - rows[0][0]).total_seconds():.0f} s")
    if total:
        print(f"availability: {100 * ok / total:.2f} %")
    for t, code in failed:
        print(f"  failed at {t.strftime('%H:%M:%S.%f')[:-3]} with {code}")
    print(f"longest gap without a 200: {longest:.2f} s"
          if failed else "no failed requests, normal interval between checks only")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "failover.log")
