"""Single-DB smoke test before bulk-loading.

Creates ONE Snowflake connection + ONE catalog for CRYPTO, prints the response
shape so we know the API actually accepts our credential format. Idempotent.
"""

import json
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

PEAKA_API_KEY = os.getenv("PEAKA_API_KEY")
SF_ACCOUNT = os.getenv("SNOWFLAKE_ACCOUNT")
SF_USER = os.getenv("SNOWFLAKE_USERNAME")
SF_PASSWORD = os.getenv("SNOWFLAKE_TOKEN") or os.getenv("SNOWFLAKE_PASSWORD")
SF_ROLE = os.getenv("SNOWFLAKE_ROLE")
SF_WAREHOUSE = os.getenv("SNOWFLAKE_WAREHOUSE")

if not all([PEAKA_API_KEY, SF_ACCOUNT, SF_USER, SF_PASSWORD, SF_ROLE, SF_WAREHOUSE]):
    sys.exit("Missing one of PEAKA_API_KEY / SNOWFLAKE_* env vars")

BASE = "https://partner.peaka.studio/api/v1"
H = {"Authorization": f"Bearer {PEAKA_API_KEY}", "Content-Type": "application/json"}
TEST_DB = "CRYPTO"


def main():
    pid = requests.get(f"{BASE}/info", headers=H, timeout=30).json()["projectId"]
    print(f"projectId={pid}")

    body = {
        "name": f"smoke-{TEST_DB.lower()}",
        "type": "SNOWFLAKE",
        "credential": {
            "account": SF_ACCOUNT,
            "user": SF_USER,
            "password": SF_PASSWORD,
            "role": SF_ROLE,
            "warehouse": SF_WAREHOUSE,
            "databaseName": TEST_DB,
        },
    }
    r = requests.post(f"{BASE}/connections/{pid}", headers=H, json=body, timeout=60)
    print(f"\nPOST /connections/{pid} -> {r.status_code}")
    print(r.text[:1500])

    if r.status_code >= 400:
        sys.exit(1)

    conn_id = r.json().get("id")
    if not conn_id:
        sys.exit("connection response missing id")
    print(f"\nconnection_id={conn_id}")

    cat_body = {"name": TEST_DB, "connectionId": conn_id}
    r = requests.post(f"{BASE}/data/projects/{pid}/catalogs", headers=H, json=cat_body, timeout=60)
    print(f"\nPOST /data/projects/{pid}/catalogs -> {r.status_code}")
    print(r.text[:1500])


if __name__ == "__main__":
    main()
