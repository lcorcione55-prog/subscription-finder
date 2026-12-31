#!/usr/bin/env python3
"""Find recurring charges in a bank or card CSV export. Runs entirely offline."""
import argparse
import csv
import re
import statistics
import sys
from collections import defaultdict
from datetime import datetime

# (name, min days, max days, charges per year, charges needed)
CADENCES = [("weekly", 6, 8, 52, 3), ("monthly", 26, 35, 12, 3),
            ("quarterly", 85, 97, 4, 3), ("yearly", 350, 380, 1, 2)]


def parse_date(text, day_first=False):
    slash = ["%d/%m/%Y", "%d/%m/%y"] if day_first else ["%m/%d/%Y", "%m/%d/%y"]
    for fmt in ["%Y-%m-%d", *slash]:
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except ValueError:
            pass
    return None


def parse_amount(text):
    text = text.strip().replace("$", "").replace(",", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    try:
        return float(text)
    except ValueError:
        return None


def merchant_key(description):
    words = re.sub(r"[^a-z ]", " ", re.sub(r"\S*\d\S*", " ", description.lower()))
    return " ".join(words.split()[:3])


def load(path, day_first=False):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols = {c.strip().lower(): c for c in reader.fieldnames or []}

        def pick(*names):
            return next((cols[n] for n in names if n in cols), None)

        date_col = pick("date", "transaction date", "posted date", "posting date")
        desc_col = pick("description", "merchant", "payee", "name", "memo")
        amount_col = pick("amount", "debit")
        if not (date_col and desc_col and amount_col):
            sys.exit("Need date, description and amount (or debit) columns.")
        rows = []
        for row in reader:
            date = parse_date(row[date_col] or "", day_first)
            amount = parse_amount(row[amount_col] or "")
            if date and amount:
                rows.append((date, row[desc_col] or "", amount))
    # Banks differ on sign. If there are negatives in an "amount" column, those are spending.
    if amount_col.strip().lower() == "amount" and any(r[2] < 0 for r in rows):
        rows = [(d, desc, -a) for d, desc, a in rows if a < 0]
    return [r for r in rows if r[2] > 0]


def find_recurring(rows):
    groups = defaultdict(list)
    for date, desc, amount in rows:
        key = merchant_key(desc)
        if key:
            groups[key].append((date, amount))
    found = []
    for name, charges in groups.items():
        charges.sort()
        if len(charges) < 2:
            continue
        gap = statistics.median((b[0] - a[0]).days for a, b in zip(charges, charges[1:]))
        typical = statistics.median(a for _, a in charges)
        steady = sum(abs(a - typical) <= typical * 0.15 for _, a in charges) / len(charges)
        for cadence, low, high, per_year, needed in CADENCES:
            if low <= gap <= high and len(charges) >= needed and steady >= 0.75:
                latest = charges[-1][1]
                found.append({"merchant": name, "cadence": cadence, "latest": latest,
                              "yearly": latest * per_year, "last_seen": charges[-1][0],
                              "price_up": latest > charges[0][1] * 1.02})
                break
    return sorted(found, key=lambda s: -s["yearly"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    parser.add_argument("--day-first", action="store_true", help="dates are DD/MM/YYYY")
    args = parser.parse_args()
    subs = find_recurring(load(args.csv_file, args.day_first))
    if not subs:
        print("No recurring charges found. A few months of history works best.")
        return
    for s in subs:
        note = "  (price went up)" if s["price_up"] else ""
        print(f"{s['merchant'][:28]:28} {s['cadence']:9} {s['latest']:9.2f}  "
              f"{s['yearly']:10.2f}/yr  last {s['last_seen']}{note}")
    print(f"\nTotal per year: {sum(s['yearly'] for s in subs):.2f}")
    print("Check 'last seen': some of these may already be cancelled.")


if __name__ == "__main__":
    main()
