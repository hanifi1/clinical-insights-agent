"""
Load the raw JSON files (from data/download_data.py) into PostgreSQL.

It keeps only the columns we need for text-to-SQL, and splits the data
into clean tables:

  faers_reports      one row per adverse event report
  faers_drugs        drugs taken in each report (suspect / concomitant / interacting)
  faers_reactions    side effects in each report
  trials             one row per clinical trial
  trial_conditions   conditions studied in each trial
  trial_interventions drugs / treatments tested in each trial
  trial_locations    countries and cities of each trial
  dpd_products       drug products approved in Canada
  dpd_ingredients    active ingredients of each Canadian product

Usage:
  pip install pandas sqlalchemy psycopg2-binary python-dotenv
  python sql/load_data.py

Needs DATABASE_URL in .env, for example:
  DATABASE_URL=postgresql://localhost/clinical
"""

import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()
engine = create_engine(os.environ["DATABASE_URL"])

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
if not RAW.exists():          # in case the files are still in raw/ at the top
    RAW = ROOT / "raw"


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def to_sql(df, table):
    df.to_sql(table, engine, if_exists="replace", index=False, chunksize=5000, method="multi")
    print(f"  {table}: {len(df):,} rows")


# ---------- FAERS ----------

SEX = {"0": "unknown", "1": "male", "2": "female"}
ROLE = {"1": "suspect", "2": "concomitant", "3": "interacting"}
OUTCOME = {
    "1": "recovered", "2": "recovering", "3": "not recovered",
    "4": "recovered with sequelae", "5": "fatal", "6": "unknown",
}
AGE_TO_YEARS = {"800": 10, "801": 1, "802": 1 / 12, "803": 1 / 52, "804": 1 / 365, "805": 1 / 8760}


def age_in_years(patient):
    try:
        age = float(patient.get("patientonsetage"))
        return round(age * AGE_TO_YEARS[patient.get("patientonsetageunit", "801")], 1)
    except (TypeError, ValueError, KeyError):
        return None


def load_faers():
    print("FAERS")
    reports, drugs, reactions = {}, [], []
    seen = set()

    for path in sorted(RAW.glob("faers_*.json")):
        for r in read_json(path):
            rid = r.get("safetyreportid")
            if not rid or rid in seen:   # the same report can be in several drug files
                continue
            seen.add(rid)
            p = r.get("patient", {})

            reports[rid] = {
                "report_id": rid,
                "receive_date": pd.to_datetime(r.get("receivedate"), format="%Y%m%d", errors="coerce"),
                "country": r.get("occurcountry"),
                "serious": r.get("serious") == "1",
                "death": r.get("seriousnessdeath") == "1",
                "hospitalization": r.get("seriousnesshospitalization") == "1",
                "patient_age_years": age_in_years(p),
                "patient_sex": SEX.get(p.get("patientsex"), "unknown"),
            }

            for d in p.get("drug", []):
                generic = d.get("openfda", {}).get("generic_name", [])
                drugs.append({
                    "report_id": rid,
                    "generic_name": generic[0].lower() if generic else None,
                    "product_name": d.get("medicinalproduct"),
                    "role": ROLE.get(d.get("drugcharacterization")),
                })

            for x in p.get("reaction", []):
                reactions.append({
                    "report_id": rid,
                    "reaction": (x.get("reactionmeddrapt") or "").lower() or None,
                    "outcome": OUTCOME.get(x.get("reactionoutcome")),
                })

    to_sql(pd.DataFrame(reports.values()), "faers_reports")
    to_sql(pd.DataFrame(drugs), "faers_drugs")
    to_sql(pd.DataFrame(reactions), "faers_reactions")


# ---------- ClinicalTrials.gov ----------

def load_trials():
    print("Clinical trials")
    trials, conditions, interventions, locations = [], [], [], []

    for s in read_json(RAW / "trials_type2_diabetes.json"):
        ps = s.get("protocolSection", {})
        ident = ps.get("identificationModule", {})
        status = ps.get("statusModule", {})
        design = ps.get("designModule", {})
        nct = ident.get("nctId")
        if not nct:
            continue

        start = status.get("startDateStruct", {}).get("date")  # "2019-03" or "2019-03-15"
        trials.append({
            "nct_id": nct,
            "title": ident.get("briefTitle"),
            "status": status.get("overallStatus"),
            "phase": ", ".join(design.get("phases", [])) or None,
            "study_type": design.get("studyType"),
            "start_date": start,
            "start_year": int(start[:4]) if start else None,
            "enrollment": design.get("enrollmentInfo", {}).get("count"),
            "sponsor": ps.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("name"),
            "brief_summary": ps.get("descriptionModule", {}).get("briefSummary"),
        })

        for c in ps.get("conditionsModule", {}).get("conditions", []):
            conditions.append({"nct_id": nct, "condition": c})

        for i in ps.get("armsInterventionsModule", {}).get("interventions", []):
            interventions.append({"nct_id": nct, "type": i.get("type"), "name": i.get("name")})

        for loc in ps.get("contactsLocationsModule", {}).get("locations", []):
            locations.append({"nct_id": nct, "country": loc.get("country"), "city": loc.get("city")})

    to_sql(pd.DataFrame(trials), "trials")
    to_sql(pd.DataFrame(conditions), "trial_conditions")
    to_sql(pd.DataFrame(interventions), "trial_interventions")
    to_sql(pd.DataFrame(locations), "trial_locations")


# ---------- Health Canada DPD ----------

def load_dpd():
    print("Health Canada DPD")
    products = pd.DataFrame(read_json(RAW / "dpd_drugproduct.json"))
    products = products.rename(columns={"drug_identification_number": "din", "class_name": "drug_class"})
    keep = [c for c in ["drug_code", "din", "brand_name", "company_name", "drug_class",
                        "descriptor", "number_of_ais", "last_update_date"] if c in products.columns]
    to_sql(products[keep], "dpd_products")

    ingr = pd.DataFrame(read_json(RAW / "dpd_activeingredient.json"))
    keep = [c for c in ["drug_code", "ingredient_name", "strength", "strength_unit",
                        "dosage_value", "dosage_unit"] if c in ingr.columns]
    ingr = ingr[keep]
    ingr["ingredient_name"] = ingr["ingredient_name"].str.lower()
    to_sql(ingr, "dpd_ingredients")


# ---------- Indexes (make joins fast) ----------

INDEXES = [
    "ALTER TABLE faers_reports ADD PRIMARY KEY (report_id)",
    "CREATE INDEX ON faers_drugs (report_id)",
    "CREATE INDEX ON faers_drugs (generic_name)",
    "CREATE INDEX ON faers_reactions (report_id)",
    "CREATE INDEX ON faers_reactions (reaction)",
    "ALTER TABLE trials ADD PRIMARY KEY (nct_id)",
    "CREATE INDEX ON trial_conditions (nct_id)",
    "CREATE INDEX ON trial_interventions (nct_id)",
    "CREATE INDEX ON trial_locations (nct_id)",
    "CREATE INDEX ON dpd_products (drug_code)",
    "CREATE INDEX ON dpd_ingredients (drug_code)",
    "CREATE INDEX ON dpd_ingredients (ingredient_name)",
]


def add_indexes():
    print("Indexes")
    with engine.begin() as conn:
        for sql in INDEXES:
            conn.execute(text(sql))


if __name__ == "__main__":
    load_faers()
    load_trials()
    load_dpd()
    add_indexes()
    print("Done.")