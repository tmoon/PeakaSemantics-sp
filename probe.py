"""Probe: rerun the 2 questions that previously failed with 'no metadata',
to confirm catalogs are now visible to the AI agent."""

import json
import os
import time

import requests
from dotenv import load_dotenv

load_dotenv()

H = {"Authorization": f"Bearer {os.getenv('PEAKA_API_KEY')}", "Content-Type": "application/json"}
BASE = "https://partner.peaka.studio/api/v1"
pid = requests.get(f"{BASE}/info", headers=H, timeout=30).json()["projectId"]

probe_dbs = {"BANK_SALES_TRADING", "PANCANCER_ATLAS_1"}
data = json.load(open("output.json"))
probes = [d for d in data if d["database"] in probe_dbs][:2]

for d in probes:
    print(f"--- {d['database']} | {d['result-file']} ---")
    print(f"Q: {d['instruction'][:120]}")
    t0 = time.time()
    r = requests.post(
        f"{BASE}/ai-agent/{pid}/chat",
        headers=H,
        json={"message": d["instruction"]},
        timeout=180,
    )
    elapsed = round(time.time() - t0)
    print(f"status={r.status_code} elapsed={elapsed}s")
    if r.status_code == 200:
        try:
            content = r.json()["result"]["messages"][1]["kwargs"]["content"]
            if content.startswith("{"):
                obj = json.loads(content)
                print(f"OK | summary: {obj.get('summary','')[:200]}")
                print(f"   data rows: {len(obj.get('data', []))}")
            else:
                print(f"AGENT_REFUSED: {content[:300]}")
        except Exception as e:
            print(f"PARSE_ERROR: {e} | body[:300]={r.text[:300]}")
    else:
        print(f"ERROR: {r.text[:300]}")
    print()
