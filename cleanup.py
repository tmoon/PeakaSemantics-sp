"""Delete Peaka catalogs (and their connections) by displayName.

Usage:
  KEEP=AIRLINES uv run python cleanup.py
  KEEP=AIRLINES,PANCANCER_ATLAS_1,GITHUB_REPOS,BANK_SALES_TRADING,F1 uv run python cleanup.py

Anything not in KEEP and not the internal 'peaka' catalog gets deleted.
"""

import json
import os
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

PEAKA_API_KEY = os.getenv("PEAKA_API_KEY")
KEEP = {s.strip() for s in os.getenv("KEEP", "").split(",") if s.strip()}
INTERNAL = {"peaka", "Peaka"}

if not PEAKA_API_KEY:
    sys.exit("PEAKA_API_KEY missing")
if not KEEP:
    sys.exit("set KEEP=<comma-separated catalog displayNames>")

BASE = "https://partner.peaka.studio/api/v1"
H = {"Authorization": f"Bearer {PEAKA_API_KEY}", "Content-Type": "application/json"}


def main():
    pid = requests.get(f"{BASE}/info", headers=H, timeout=30).json()["projectId"]
    cats = requests.get(f"{BASE}/data/projects/{pid}/catalogs", headers=H, timeout=30).json()
    conns = requests.get(f"{BASE}/connections/{pid}", headers=H, timeout=30).json()
    if isinstance(conns, dict):
        conns = conns.get("data", [])

    print(f"start: {len(cats)} catalogs, {len(conns)} connections | KEEP: {sorted(KEEP)}")

    to_delete_cat_ids = []
    to_delete_conn_ids = set()
    for c in cats:
        display = c.get("displayName") or c.get("name")
        if display in KEEP or display in INTERNAL or c.get("catalogType") == "internal":
            continue
        to_delete_cat_ids.append((c["id"], display))
        if c.get("connectionId"):
            to_delete_conn_ids.add(c["connectionId"])

    print(f"\ndeleting {len(to_delete_cat_ids)} catalogs + {len(to_delete_conn_ids)} connections")

    for cid, display in to_delete_cat_ids:
        r = requests.delete(f"{BASE}/data/projects/{pid}/catalogs/{cid}", headers=H, timeout=30)
        ok = r.status_code in (200, 204)
        print(f"  cat {display:<40s} {r.status_code} {'OK' if ok else r.text[:200]}")
        time.sleep(0.3)

    for connid in to_delete_conn_ids:
        r = requests.delete(f"{BASE}/connections/{pid}/{connid}", headers=H, timeout=30)
        ok = r.status_code in (200, 204)
        print(f"  conn {connid[:36]:<40s} {r.status_code} {'OK' if ok else r.text[:200]}")
        time.sleep(0.3)

    cats_after = requests.get(f"{BASE}/data/projects/{pid}/catalogs", headers=H, timeout=30).json()
    print(f"\nend: {len(cats_after)} catalogs remaining")
    for c in cats_after:
        print(f"  - {c.get('displayName') or c.get('name')} ({c.get('catalogType')})")


if __name__ == "__main__":
    main()
