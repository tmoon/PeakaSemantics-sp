import json
import os
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

API_TOKEN = os.getenv("PEAKA_API_KEY")
if not API_TOKEN or API_TOKEN.startswith("<"):
    sys.exit("PEAKA_API_KEY not set in .env")

GET_URL = "https://partner.peaka.studio/api/v1/info"
POST_URL = "https://partner.peaka.studio/api/v1/ai-agent/{project_id}/chat"
INPUT_FILE = "output.json"
OUTPUT_FILE = "results.json"
REQUEST_TIMEOUT = 180

headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json",
}

with open(INPUT_FILE, "r") as f:
    data = json.load(f)

# Optional: limit to a comma-separated list of result-file IDs (set via env)
SAMPLE_FILTER = os.getenv("SAMPLE_FILTER", "").strip()
if SAMPLE_FILTER:
    keep = {s.strip() for s in SAMPLE_FILTER.split(",") if s.strip()}
    data = [d for d in data if d.get("result-file") in keep]
    print(f"SAMPLE_FILTER active: filtered to {len(data)} questions", flush=True)

if os.path.exists(OUTPUT_FILE):
    with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
        results = json.load(f)
else:
    results = []

done_keys = {(r.get("database"), r.get("question")) for r in results}

info = requests.get(GET_URL, headers=headers, timeout=30).json()
project_id = info.get("projectId")
print(f"project_id={project_id} | already_done={len(done_keys)} | total={len(data)}", flush=True)

for idx, item in enumerate(data, 1):
    database = item.get("database")
    question = item.get("instruction")
    result_file = item.get("result-file")
    key = (database, question)

    if key in done_keys:
        continue

    start = time.time()
    try:
        response = requests.post(
            POST_URL.format(project_id=project_id),
            headers=headers,
            json={"message": question},
            timeout=REQUEST_TIMEOUT,
        )
        elapsed = round(time.time() - start)

        if response.status_code == 200:
            try:
                reply = response.json()
                content_raw = reply["result"]["messages"][1]["kwargs"]["content"]
            except (KeyError, IndexError, ValueError) as e:
                content_raw = f"PARSE_ERROR: {e} | body={response.text[:500]}"
            entry = {
                "database": database,
                "question": question,
                "result-file": result_file,
                "result": content_raw,
                "response_time": elapsed,
            }
        else:
            entry = {
                "database": database,
                "question": question,
                "result-file": result_file,
                "result": f"ERROR {response.status_code}: {response.text[:500]}",
                "response_time": elapsed,
            }
    except requests.RequestException as e:
        entry = {
            "database": database,
            "question": question,
            "result-file": result_file,
            "result": f"REQUEST_EXCEPTION: {type(e).__name__}: {e}",
            "response_time": round(time.time() - start),
        }

    results.append(entry)
    done_keys.add(key)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    status = "OK" if entry["result"][:1] == "{" else "ERR"
    print(f"[{idx:3d}/{len(data)}] {status} {database:25s} {entry['response_time']:3d}s {question[:70]}", flush=True)

print(f"done. wrote {len(results)} entries to {OUTPUT_FILE}", flush=True)
