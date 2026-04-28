"""Connect Snowflake to the Peaka project and register one catalog per
Spider2-Snow database referenced in output.json.

Reads Snowflake creds from .env:
  SNOWFLAKE_USERNAME, SNOWFLAKE_PASSWORD (PAT recommended), SNOWFLAKE_ACCOUNT,
  SNOWFLAKE_ROLE, SNOWFLAKE_WAREHOUSE

Reads PEAKA_API_KEY from .env.

Idempotent: skips connections/catalogs that already exist (matched by name).
"""

import json
import os
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

PEAKA_API_KEY = os.getenv("PEAKA_API_KEY")
SF_ACCOUNT = os.getenv("SNOWFLAKE_ACCOUNT", "RSRSBDK-YDB67606")
SF_USER = os.getenv("SNOWFLAKE_USERNAME")
SF_PASSWORD = os.getenv("SNOWFLAKE_TOKEN") or os.getenv("SNOWFLAKE_PASSWORD")
SF_ROLE = os.getenv("SNOWFLAKE_ROLE", "PARTICIPANT")
SF_WAREHOUSE = os.getenv("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH_PARTICIPANT")

if not PEAKA_API_KEY:
    sys.exit("PEAKA_API_KEY missing in .env")
if not SF_USER or not SF_PASSWORD:
    sys.exit("SNOWFLAKE_USERNAME / SNOWFLAKE_TOKEN missing in .env")

BASE = "https://partner.peaka.studio/api/v1"
HEADERS = {
    "Authorization": f"Bearer {PEAKA_API_KEY}",
    "Content-Type": "application/json",
}
INPUT_FILE = "output.json"
CONNECTION_NAME = "spider2-snow-conn"


def get_project_id():
    r = requests.get(f"{BASE}/info", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()["projectId"]


def list_connections(project_id):
    r = requests.get(f"{BASE}/connections/{project_id}", headers=HEADERS, timeout=30)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    body = r.json()
    return body if isinstance(body, list) else body.get("data", [])


def list_catalogs(project_id):
    r = requests.get(f"{BASE}/data/projects/{project_id}/catalogs", headers=HEADERS, timeout=30)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    body = r.json()
    return body if isinstance(body, list) else body.get("data", [])


def post_with_retry(url, body, label, max_attempts=5):
    delay = 2
    last_err = None
    for attempt in range(1, max_attempts + 1):
        try:
            r = requests.post(url, headers=HEADERS, json=body, timeout=60)
            if r.status_code >= 400:
                last_err = f"HTTP {r.status_code}: {r.text[:300]}"
                if r.status_code in (429, 502, 503, 504):
                    time.sleep(delay)
                    delay = min(delay * 2, 30)
                    continue
                return None, last_err
            return r.json(), None
        except requests.RequestException as e:
            last_err = f"{type(e).__name__}: {e}"
            print(f"    retry {attempt}/{max_attempts} for {label} after {delay}s ({last_err[:120]})", flush=True)
            time.sleep(delay)
            delay = min(delay * 2, 30)
    return None, last_err


def create_connection(project_id, sf_database):
    body = {
        "name": f"{CONNECTION_NAME}-{sf_database.lower()}",
        "type": "SNOWFLAKE",
        "credential": {
            "account": SF_ACCOUNT,
            "user": SF_USER,
            "password": SF_PASSWORD,
            "role": SF_ROLE,
            "warehouse": SF_WAREHOUSE,
            "databaseName": sf_database,
        },
    }
    return post_with_retry(f"{BASE}/connections/{project_id}", body, f"conn:{sf_database}")


def create_catalog(project_id, name, connection_id):
    body = {"name": name, "connectionId": connection_id}
    return post_with_retry(f"{BASE}/data/projects/{project_id}/catalogs", body, f"cat:{name}")


def main():
    project_id = get_project_id()
    print(f"project_id={project_id}", flush=True)

    with open(INPUT_FILE) as f:
        data = json.load(f)
    db_ids = sorted({d["database"] for d in data})
    print(f"databases to load: {len(db_ids)}", flush=True)

    existing_conns = {c.get("name"): c for c in list_connections(project_id)}
    existing_cats = {c.get("displayName") or c.get("name"): c for c in list_catalogs(project_id)}
    print(f"existing connections: {len(existing_conns)} | existing catalogs: {len(existing_cats)}", flush=True)

    summary = {"created_conns": 0, "reused_conns": 0, "created_cats": 0, "reused_cats": 0, "errors": []}

    for db in db_ids:
        conn_name = f"{CONNECTION_NAME}-{db.lower()}"
        cat_name = db

        if conn_name in existing_conns:
            conn = existing_conns[conn_name]
            summary["reused_conns"] += 1
        else:
            conn, err = create_connection(project_id, db)
            if err:
                print(f"  [conn FAIL] {db}: {err}", flush=True)
                summary["errors"].append({"db": db, "stage": "connection", "error": err})
                continue
            summary["created_conns"] += 1
            time.sleep(1.5)

        conn_id = conn.get("id")
        if not conn_id:
            print(f"  [conn FAIL] {db}: no id in response {conn}", flush=True)
            summary["errors"].append({"db": db, "stage": "connection_id", "error": str(conn)})
            continue

        if cat_name in existing_cats:
            summary["reused_cats"] += 1
            print(f"  [ok] {db} (reused)", flush=True)
            continue

        cat, err = create_catalog(project_id, cat_name, conn_id)
        if err:
            print(f"  [cat FAIL] {db}: {err}", flush=True)
            summary["errors"].append({"db": db, "stage": "catalog", "error": err})
            continue
        summary["created_cats"] += 1
        print(f"  [ok] {db}", flush=True)
        time.sleep(1.5)

    print("\n=== summary ===", flush=True)
    print(json.dumps(summary, indent=2), flush=True)

    with open("setup_report.json", "w") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
