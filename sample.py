"""Pick 20 questions stratified by difficulty (gold-SQL line count) and DB diversity.

Difficulty proxy: line count of the gold .sql file in sql/.
- easy:   <=30 lines
- medium: 31-70
- hard:   71+

Allocation: 7 easy + 7 medium + 6 hard.
Within each tier, sample across distinct databases first to maximize DB coverage,
then fill remaining slots randomly. Reproducible via SEED.
"""

import json
import os
import random
from collections import defaultdict

SEED = 42
SAMPLE_SIZE = 20
ALLOC = {"easy": 7, "medium": 7, "hard": 6}


def difficulty(lines):
    if lines <= 30:
        return "easy"
    if lines <= 70:
        return "medium"
    return "hard"


def main():
    random.seed(SEED)
    data = json.load(open("output.json"))

    enriched = []
    for d in data:
        rf = d["result-file"]
        path = f"sql/{rf}.sql"
        if not os.path.exists(path):
            continue
        n_lines = sum(1 for _ in open(path))
        enriched.append({**d, "lines": n_lines, "difficulty": difficulty(n_lines)})

    by_tier = defaultdict(list)
    for e in enriched:
        by_tier[e["difficulty"]].append(e)

    print(f"corpus: total={len(enriched)} | easy={len(by_tier['easy'])} medium={len(by_tier['medium'])} hard={len(by_tier['hard'])}")

    picked = []
    for tier, n in ALLOC.items():
        pool = by_tier[tier][:]
        random.shuffle(pool)
        seen_dbs = set()
        chosen = []
        for e in pool:
            if e["database"] not in seen_dbs:
                chosen.append(e)
                seen_dbs.add(e["database"])
            if len(chosen) >= n:
                break
        i = 0
        while len(chosen) < n and i < len(pool):
            if pool[i] not in chosen:
                chosen.append(pool[i])
            i += 1
        picked.extend(chosen)

    print(f"\npicked {len(picked)} questions:")
    print(f"{'rf':<14} {'db':<32} {'lines':>5}  {'diff':<7}")
    for p in picked:
        print(f"  {p['result-file']:<14} {p['database']:<32} {p['lines']:>5}  {p['difficulty']:<7}")

    rfs = [p["result-file"] for p in picked]
    with open("sample.json", "w") as f:
        json.dump({"seed": SEED, "result_files": rfs, "items": picked}, f, indent=2)
    print(f"\nwrote sample.json (use with: SAMPLE_FILTER=$(cat sample.json | jq -r '.result_files | join(\",\")') uv run python test_peaka.py)")


if __name__ == "__main__":
    main()
