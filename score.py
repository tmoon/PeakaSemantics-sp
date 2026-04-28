"""Score Peaka results.json against Spider 2.0-Snow ground-truth CSVs in exec_result/.

Comparison policy:
- Multi-variant ground truth (sf_bq###_a, _b, _c): pass if any variant matches.
- Numeric values compared with relative+absolute tolerance.
- Rows compared as multisets (order-insensitive). Spider's official grader is
  order-sensitive only when the gold SQL has ORDER BY; we don't track that here,
  so multiset is the safe lenient choice.
- Column order within a row is preserved (matches the gold CSV column order).
"""

import csv
import json
import os
import re
import sys
from collections import Counter

RESULTS_FILE = "results.json"
INPUT_FILE = "output.json"
EXEC_DIR = "exec_result"
ABS_TOL = 1e-2
REL_TOL = 1e-2


def load_gold_variants(result_file):
    """Return list of CSV row lists (one per accepted variant)."""
    candidates = [
        result_file,
        *(f"{result_file}_{s}" for s in ("a", "b", "c", "d")),
    ]
    variants = []
    for c in candidates:
        path = os.path.join(EXEC_DIR, f"{c}.csv")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                rows = list(csv.reader(f))
            if rows:
                variants.append(rows[1:])  # drop header
    return variants


def parse_peaka_data(result_str):
    """Extract row-of-rows from Peaka response. Returns None on failure."""
    if not isinstance(result_str, str) or not result_str.startswith("{"):
        return None
    try:
        obj = json.loads(result_str)
    except json.JSONDecodeError:
        return None
    data = obj.get("data")
    if data is None:
        return None
    rows = []
    for row in data:
        if not isinstance(row, list):
            return None
        rows.append([cell.get("value") for cell in row])
    return rows


def normalize_cell(v):
    """Coerce a cell to a comparable canonical form."""
    if v is None or v == "" or (isinstance(v, str) and v.lower() in ("null", "none", "nan")):
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip()
        if re.fullmatch(r"-?\d+(\.\d+)?([eE][+-]?\d+)?", s):
            return float(s)
        return s.lower()
    return str(v)


def cells_equal(a, b):
    a, b = normalize_cell(a), normalize_cell(b)
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, float) and isinstance(b, float):
        if a == b:
            return True
        denom = max(abs(a), abs(b), 1.0)
        return abs(a - b) <= max(ABS_TOL, REL_TOL * denom)
    return a == b


def rows_equal_multiset(pred_rows, gold_rows):
    """Multiset row equality with column-order preserved."""
    if len(pred_rows) != len(gold_rows):
        return False
    if not gold_rows:
        return True

    n_cols = len(gold_rows[0])
    pred = [tuple(r[:n_cols]) if len(r) >= n_cols else None for r in pred_rows]
    if any(p is None for p in pred):
        return False

    used = [False] * len(gold_rows)
    for p in pred:
        match_idx = None
        for j, g in enumerate(gold_rows):
            if used[j]:
                continue
            if all(cells_equal(p[k], g[k]) for k in range(n_cols)):
                match_idx = j
                break
        if match_idx is None:
            return False
        used[match_idx] = True
    return True


def classify_failure(entry, pred_rows, variants):
    """Coarse failure-bucket classification for triage."""
    raw = entry.get("result", "")
    if isinstance(raw, str):
        if raw.startswith("ERROR "):
            return "api_error"
        if raw.startswith("REQUEST_EXCEPTION"):
            return "request_exception"
        if raw.startswith("PARSE_ERROR"):
            return "parse_error"
    if pred_rows is None:
        return "no_data_returned"
    if not pred_rows:
        return "empty_result"
    if not variants:
        return "no_gold"
    g0 = variants[0]
    if not g0:
        return "gold_empty"
    if len(pred_rows) != len(g0):
        return "row_count_mismatch"
    if pred_rows and len(pred_rows[0]) != len(g0[0]):
        return "col_count_mismatch"
    return "value_mismatch"


def main():
    results = json.load(open(RESULTS_FILE))
    inputs = json.load(open(INPUT_FILE))
    rf_by_question = {(d["database"], d["instruction"]): d["result-file"] for d in inputs}

    per_db = {}
    failures = Counter()
    detailed = []

    for entry in results:
        rf = entry.get("result-file") or rf_by_question.get((entry.get("database"), entry.get("question")))
        if not rf:
            continue
        variants = load_gold_variants(rf)
        pred = parse_peaka_data(entry.get("result", ""))

        passed = False
        if pred is not None and variants:
            for v in variants:
                if rows_equal_multiset(pred, v):
                    passed = True
                    break

        bucket = "pass" if passed else classify_failure(entry, pred, variants)
        failures[bucket] += 1

        db = entry.get("database", "?")
        per_db.setdefault(db, [0, 0])
        per_db[db][0] += int(passed)
        per_db[db][1] += 1

        detailed.append({
            "result_file": rf,
            "database": db,
            "passed": passed,
            "bucket": bucket,
            "response_time": entry.get("response_time"),
        })

    total_pass = sum(p for p, _ in per_db.values())
    total = sum(t for _, t in per_db.values())

    print(f"\n=== Spider 2.0-Snow on Peaka ===")
    print(f"Overall: {total_pass}/{total} = {100*total_pass/max(total,1):.1f}%\n")

    print("Per-database:")
    for db in sorted(per_db):
        p, t = per_db[db]
        print(f"  {db:30s} {p:2d}/{t:2d}  {100*p/t:5.1f}%")

    print("\nFailure buckets:")
    for bucket, n in failures.most_common():
        print(f"  {bucket:25s} {n:3d}")

    with open("score_report.json", "w") as f:
        json.dump({
            "overall": {"passed": total_pass, "total": total, "pct": 100*total_pass/max(total,1)},
            "per_database": {db: {"passed": p, "total": t} for db, (p, t) in per_db.items()},
            "failure_buckets": dict(failures),
            "detail": detailed,
        }, f, indent=2)
    print("\nWrote score_report.json")


if __name__ == "__main__":
    main()
