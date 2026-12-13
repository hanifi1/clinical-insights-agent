"""
Download public data for the Clinical Insights Agent (first focus: type 2 diabetes).

Sources:
  1. openFDA FAERS        - adverse event reports        (structured)
  2. openFDA drug labels  - official label text           (text, for RAG)
  3. ClinicalTrials.gov   - trial records (API v2)        (structured + text)
  4. Health Canada DPD    - drugs approved in Canada      (structured)

Usage:
  pip install requests python-dotenv
  python data/download_data.py

Optional: put OPENFDA_API_KEY=... in your .env file (free key: https://open.fda.gov/apis/authentication/)
Without a key openFDA allows 1,000 requests per day, which is enough for this script.

Files are saved in data/raw/ (this folder is in .gitignore, do not commit it).
"""

import json
import os
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()
OPENFDA_KEY = os.getenv("OPENFDA_API_KEY")

RAW = Path(__file__).parent / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# Type 2 diabetes drugs to start with (generic names)
DRUGS = [
    "metformin",
    "sitagliptin",
    "empagliflozin",
    "dapagliflozin",
    "semaglutide",
    "liraglutide",
    "glipizide",
]
CONDITION = "type 2 diabetes"

MAX_FAERS_PER_DRUG = 5000  # keep it small at first; openFDA skip limit is 25,000


def save(name, data):
    path = RAW / name
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  saved {path}  ({len(data)} records)")


def openfda_get(endpoint, search, limit=1000, skip=0):
    params = {"search": search, "limit": limit, "skip": skip}
    if OPENFDA_KEY:
        params["api_key"] = OPENFDA_KEY
    r = requests.get(f"https://api.fda.gov/drug/{endpoint}.json", params=params, timeout=60)
    if r.status_code == 404:  # openFDA returns 404 when there are no more results
        return []
    r.raise_for_status()
    time.sleep(0.3)  # be polite with the API
    return r.json().get("results", [])


# 1. FAERS adverse event reports
def download_faers():
    print("1. openFDA FAERS adverse events")
    for drug in DRUGS:
        search = f'patient.drug.openfda.generic_name:"{drug}"'
        rows, skip = [], 0
        while skip < MAX_FAERS_PER_DRUG:
            batch = openfda_get("event", search, limit=1000, skip=skip)
            if not batch:
                break
            rows.extend(batch)
            skip += 1000
        save(f"faers_{drug}.json", rows)


# 2. Drug labels (text for RAG)
def download_labels():
    print("2. openFDA drug labels")
    for drug in DRUGS:
        search = f'openfda.generic_name:"{drug}"'
        save(f"label_{drug}.json", openfda_get("label", search, limit=20))


# 3. ClinicalTrials.gov API v2
def download_trials():
    print("3. ClinicalTrials.gov trials")
    url = "https://clinicaltrials.gov/api/v2/studies"
    params = {"query.cond": CONDITION, "pageSize": 1000, "format": "json"}
    studies = []
    while True:
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        data = r.json()
        studies.extend(data.get("studies", []))
        token = data.get("nextPageToken")
        if not token:
            break
        params["pageToken"] = token
        time.sleep(0.3)
    save("trials_type2_diabetes.json", studies)


# 4. Health Canada Drug Product Database
def download_dpd():
    print("4. Health Canada DPD")
    base = "https://health-products.canada.ca/api/drug"
    for endpoint in ["drugproduct", "activeingredient"]:
        r = requests.get(f"{base}/{endpoint}/", params={"lang": "en", "type": "json"}, timeout=300)
        r.raise_for_status()
        save(f"dpd_{endpoint}.json", r.json())


if __name__ == "__main__":
    download_faers()
    download_labels()
    download_trials()
    download_dpd()
    print("Done.")
