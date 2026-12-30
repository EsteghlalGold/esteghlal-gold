"""Esteghlal Gold | Audit minute samples and build approximate OHLC candles.

Python 3.9+, standard library only. Examples:
    python gold_candles.py --demo
    python gold_candles.py prices.csv --minutes 15 > candles.csv

Input CSV (one instrument, one price unit, one session per file):
timestamp,price
2025-01-02 09:00,100
2025-01-02 09:01,102.50

Use local Tehran minute labels. Each row represents one completed minute's
sample. High and low reflect sampled prices only. From the first observed
bucket through the last, missing minutes suppress OHLC for the entire bucket.
No trading calendar is assumed. No network access or API keys are required.
"""

import argparse
import csv
import io
import sys
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

DEMO = """timestamp,price
2025-01-02 09:00,100
2025-01-02 09:01,103
2025-01-02 09:02,99
2025-01-02 09:03,101
2025-01-02 09:04,102
2025-01-02 09:05,104
2025-01-02 09:07,105
2025-01-02 09:08,102
2025-01-02 09:09,103
"""
MINUTE = timedelta(minutes=1)


def read_samples(stream):
    rows = csv.reader(stream, strict=True)
    if next(rows, None) != ["timestamp", "price"]:
        raise ValueError("Expected CSV header timestamp,price")
    samples = {}
    for row in rows:
        try:
            label, raw = row
            stamp = datetime.strptime(label, "%Y-%m-%d %H:%M")
            price = Decimal(raw)
            if not price.is_finite() or price <= 0:
                raise ValueError("Price must be finite and positive")
            if stamp in samples:
                raise ValueError("Duplicate minute")
        except (InvalidOperation, ValueError) as error:
            raise ValueError(f"CSV line {rows.line_num}: {error}") from error
        samples[stamp] = price
    if not samples:
        raise ValueError("No samples")
    if min(samples).date() != max(samples).date():
        raise ValueError("Use one calendar day per file")
    return samples


def candles(samples, minutes):
    if minutes not in (5, 15, 30, 60):
        raise ValueError("Unsupported interval")
    first, last = min(samples), max(samples)
    start = first - (first.minute % minutes) * MINUTE
    while start <= last:
        values = [samples.get(start + i * MINUTE) for i in range(minutes)]
        missing = values.count(None)
        ohlc = ("", "", "", "") if missing else (
            values[0], max(values), min(values), values[-1]
        )
        yield (start.strftime("%Y-%m-%d %H:%M"), minutes, missing, *ohlc)
        start += minutes * MINUTE


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("file", nargs="?")
    source.add_argument("--demo", action="store_true")
    parser.add_argument("--minutes", type=int, choices=(5, 15, 30, 60), default=5)
    args = parser.parse_args()
    try:
        with (io.StringIO(DEMO) if args.demo else
              open(args.file, encoding="utf-8-sig", newline="")) as stream:
            samples = read_samples(stream)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["start", "minutes", "missing_minutes", "open", "high", "low", "close"])
    writer.writerows(candles(samples, args.minutes))


if __name__ == "__main__":
    main()
