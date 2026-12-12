

# %%'



#%% 1. IMPORTS & CONFIGURATION
# ==============================================================================
# Goal: Load the required libraries and define our endpoints.
#
# - requests   : Sends HTTP GET requests to the live HL7 FHIR REST API.
# - json       : Converts Python dictionaries into JSON strings for PostgreSQL JSONB.
# - hashlib    : Performs one-way SHA-256 cryptographic hashing to pseudonymize patient IDs.
# - pandas     : Organizes parsed FHIR records into tabular DataFrames for inspection/upload.
# - sqlalchemy : Manages the connection pool and translates Python/SQL commands to PostgreSQL
#                (uses the psycopg2-binary driver automatically under the hood).

import hashlib
import json
import requests
import pandas as pd
from sqlalchemy import create_engine, text

# Cloud PostgreSQL connection string from Neon.
# Note: We use ?sslmode=require for encrypted transport and omit &channel_binding=require,
# which older local libpq/psycopg2 builds sometimes reject.
# SECURITY REMINDER: Never commit a real password to a public GitHub repo!
import os
DB_URL = os.getenv("DATABASE_URL")


# Public HAPI FHIR R4 test server (contains synthetic/de-identified HL7 FHIR resources).
FHIR_BASE = "https://hapi.fhir.org/baseR4"

# Salt string added before hashing patient IDs so identical IDs cannot be reversed
# via standard lookup tables (a basic GDPR pseudonymization pattern for secondary use).
PSEUDO_SALT = "clinical-secondary-use-demo-2026"


#%% 2. HELPER FUNCTIONS (PRIVACY & FHIR API INGESTION)
# ==============================================================================
# Goal: Keep pseudonymization and HTTP fetching clean and reusable.

def pseudonymize(raw_reference: str | None) -> str | None:
    """
    Replaces a direct FHIR patient reference (e.g. 'Patient/12345') with a
    deterministic 16-character SHA-256 hash.

    Why deterministic? Because 'Patient/12345' in the Patients table MUST hash
    to the exact same pseudonym as 'Patient/12345' inside Observations and Conditions,
    otherwise SQL JOINs between tables would break!
    """
    if not raw_reference:
        return None
    salted = f"{PSEUDO_SALT}:{raw_reference}".encode("utf-8")
    return hashlib.sha256(salted).hexdigest()[:16]


def fetch_fhir_bundle(resource_type: str, params: dict) -> list[dict]:
    """
    Queries a FHIR REST endpoint and returns the list of entries inside the
    returned FHIR 'Bundle' object.

    In HL7 FHIR, search queries return a wrapper JSON called a 'Bundle' whose
    actual clinical objects live inside the 'entry' list:
      { "resourceType": "Bundle", "entry": [ {"resource": {...}}, ... ] }
    """
    url = f"{FHIR_BASE}/{resource_type}"
    response = requests.get(url, params=params, timeout=45)
    response.raise_for_status()  # Stops immediately if the server returns 4xx/5xx error
    bundle = response.json()
    return bundle.get("entry", [])


#%% 3. PULL LIVE FHIR RESOURCES FROM THE PUBLIC SERVER
# ==============================================================================
# Goal: Download real FHIR R4 JSON bundles for Observations (labs/vitals),
#       Conditions (diagnoses), and their linked Patient records.
#
# SPYDER TIP: After running this cell, double-click 'obs_entries' in Spyder's
# Variable Explorer and open entry [0] -> 'resource' to see raw HL7 FHIR JSON!

print("Fetching Observation resources + linked Patients...")
obs_entries = fetch_fhir_bundle(
    "Observation",
    params={
        "_count": 50,                      # Limit to 50 Observations for fast testing
        "_include": "Observation:subject", # Also include the linked Patient resource!
        "value-quantity": "gt0",           # Prefer Observations that have numeric values
        "_format": "json",                 # Request JSON instead of XML
    },
)

print("Fetching Condition resources + linked Patients...")
cond_entries = fetch_fhir_bundle(
    "Condition",
    params={
        "_count": 50,                      # Limit to 50 Conditions (diagnoses)
        "_include": "Condition:subject",   # Also include the linked Patient resource!
        "_format": "json",
    },
)

print(f"Downloaded {len(obs_entries)} observation/patient entries "
      f"and {len(cond_entries)} condition/patient entries.")
# out :
    # Downloaded 82 observation/patient entries and 78 condition/patient entries.

# %%% explore

type(obs_entries)
# Out[4]: list

obs_entries[0]
'''
    Out[5]: 
    {'fullUrl': 'https://hapi.fhir.org/baseR4/Observation/site-benevento-calore-01-cadmium-dissolved-1790854200-2',
     'resource': {'resourceType': 'Observation',
      'id': 'site-benevento-calore-01-cadmium-dissolved-1790854200-2',
      'meta': {'versionId': '1',
       'lastUpdated': '2026-10-04T05:50:59.684-04:00',
       'source': '#sJmjk2b4b3pJRGBG',
       'profile': ['http://hl7.eu/fhir/ig/oah/StructureDefinition/observation-indicators-oah'],
       'tag': [{'system': 'http://hl7.eu/fhir/ig/oah/CodeSystem/dataset-tag',
         'code': 'oah-demo',
         'display': 'oah-demo'}]},
      'status': 'final',
      'code': {'coding': [{'system': 'http://hl7.eu/fhir/ig/oah/CodeSystem/temporarySystem-oah-eu',
         'code': 'cadmium_dissolved',
         'display': 'cadmium_dissolved'}]},
      'subject': {'reference': 'Location/site-benevento-calore-01'},
      'effectiveDateTime': '2026-10-01T11:30:00+00:00',
      'valueQuantity': {'value': 0.0007,
       'unit': 'mg/L',
       'system': 'http://unitsofmeasure.org',
       'code': 'mg/L'},
      'specimen': {'reference': 'Specimen/site-benevento-calore-01-specimen'},
      'device': {'reference': 'Device/BENEVENTO-WQ-DEVICE-01',
       'display': 'BENEVENTO-WQ-DEVICE-01'}},
     'search': {'mode': 'match'}}
'''


obs_entries[20]
'''
    Out[6]: 
    {'fullUrl': 'https://hapi.fhir.org/baseR4/Observation/365182',
     'resource': {'resourceType': 'Observation',
      'id': '365182',
      'meta': {'versionId': '1',
       'lastUpdated': '2026-10-31T15:19:29.001-04:00',
       'source': '#ib5YwI3KbcqdWDFp'},
      'status': 'final',
      'category': [{'coding': [{'system': 'http://terminology.hl7.org/CodeSystem/observation-category',
          'code': 'laboratory',
          'display': 'Laboratory'}]}],
      'code': {'text': 'IG#'},
      'subject': {'type': 'Patient',
       'identifier': {'system': 'urn:ilabbridge:medical-number',
        'value': '1992-01-01-29131'},
       'display': 'Hasan Darwish'},
      'effectiveDateTime': '2026-10-20T03:10:26Z',
      'issued': '2026-10-27T04:15:26Z',
      'valueQuantity': {'value': 0.01, 'unit': '10*3/uL'},
      'interpretation': [{'coding': [{'system': 'http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation',
          'code': 'N',
          'display': 'Normal'}],
        'text': 'Normal'}],
      'specimen': {'reference': 'Specimen/365161', 'type': 'Specimen'}},
     'search': {'mode': 'match'}}
'''

#%% 4. PARSE & FLATTEN NESTED FHIR JSON INTO RELATIONAL RECORDS
# ==============================================================================
# Goal: Extract clean fields from deeply nested FHIR JSON dictionaries.
#
# Notice WHY clinical data engineering is non-trivial:
# - Real FHIR fields are optional and deeply nested (e.g. code -> coding -> [0] -> display).
# - We use `(res.get("key") or {})` instead of `res.get("key", {})` so even if a key
#   exists with value `None`, our parser won't crash with AttributeError.
# - We keep BOTH:
#     1) Flattened relational tables (patients, observations, conditions) for fast SQL/BI.
#     2) Raw JSON documents (raw_docs) to store in PostgreSQL's native JSONB column
#        so no original clinical detail is ever lost.

patients = {}       # Dict keyed by pseudo_id to automatically deduplicate patients
observations = []   # List of flattened lab/vital rows
conditions = []     # List of flattened diagnosis rows
raw_docs = []       # List of full raw JSON payloads for PostgreSQL JSONB storage

for entry in obs_entries + cond_entries:
    res = entry.get("resource") or {}
    rtype = res.get("resourceType")
    rid = res.get("id")

    if not rtype or not rid:
        continue

    # Save the untouched raw FHIR JSON for the raw_fhir_resources (JSONB) table
    raw_docs.append({
        "resource_id": f"{rtype}/{rid}",
        "resource_type": rtype,
        "payload": json.dumps(res),
    })

    # --- Case A: Patient Resource (Demographics) ---
    if rtype == "Patient":
        pseudo_id = pseudonymize(f"Patient/{rid}")

        # Safely extract ONLY birth_year (coarsening full birthDate reduces re-identification risk)
        bdate = res.get("birthDate")
        birth_year = int(bdate[:4]) if isinstance(bdate, str) and bdate[:4].isdigit() else None

        patients[pseudo_id] = {
            "patient_pseudo_id": pseudo_id,
            "gender": res.get("gender") or "unknown",
            "birth_year": birth_year,
        }

    # --- Case B: Observation Resource (Labs, Vitals — typically LOINC-coded) ---
    elif rtype == "Observation":
        code_obj = res.get("code") or {}
        codings = code_obj.get("coding") or [{}]
        primary_coding = codings[0] if isinstance(codings[0], dict) else {}

        val_qty = res.get("valueQuantity") or {}
        subject_ref = (res.get("subject") or {}).get("reference")

        observations.append({
            "obs_id": str(rid),
            "patient_pseudo_id": pseudonymize(subject_ref),
            "effective_dt": res.get("effectiveDateTime"),
            "code_system": primary_coding.get("system"),     # e.g. http://loinc.org
            "loinc_code": primary_coding.get("code"),        # e.g. 29463-7
            "test_name": primary_coding.get("display") or code_obj.get("text"),
            "value_num": val_qty.get("value"),
            "unit": val_qty.get("unit"),
        })

    # --- Case C: Condition Resource (Diagnoses — typically SNOMED CT / ICD-10 coded) ---
    elif rtype == "Condition":
        code_obj = res.get("code") or {}
        codings = code_obj.get("coding") or [{}]
        primary_coding = codings[0] if isinstance(codings[0], dict) else {}

        subject_ref = (res.get("subject") or {}).get("reference")

        conditions.append({
            "cond_id": str(rid),
            "patient_pseudo_id": pseudonymize(subject_ref),
            "recorded_dt": res.get("recordedDate"),
            "code_system": primary_coding.get("system"),     # e.g. http://snomed.info/sct
            "snomed_code": primary_coding.get("code"),
            "diagnosis_name": primary_coding.get("display") or code_obj.get("text"),
        })


#%% 5. BUILD & INSPECT PANDAS DATAFRAMES LOCALLY (SPYDER CHECKPOINT)
# ==============================================================================
# Goal: Convert parsed lists into clean, deduplicated DataFrames and inspect
#       real-world data quality issues BEFORE uploading to PostgreSQL.
#
# SPYDER TIP: Open df_patients, df_observations, and df_conditions in Variable
# Explorer right here. Notice missing dates, missing units, or mixed code systems —
# that real-world messiness is exactly what secondary-use pipelines must handle!

df_patients = pd.DataFrame(
    list(patients.values()),
    columns=["patient_pseudo_id", "gender", "birth_year"],
).drop_duplicates(subset=["patient_pseudo_id"])

df_observations = pd.DataFrame(
    observations,
    columns=[
        "obs_id", "patient_pseudo_id", "effective_dt",
        "code_system", "loinc_code", "test_name", "value_num", "unit",
    ],
).drop_duplicates(subset=["obs_id"])

df_conditions = pd.DataFrame(
    conditions,
    columns=[
        "cond_id", "patient_pseudo_id", "recorded_dt",
        "code_system", "snomed_code", "diagnosis_name",
    ],
).drop_duplicates(subset=["cond_id"])

print("Local DataFrame shapes:")
print(f"  df_patients     : {df_patients.shape}")
print(f"  df_observations : {df_observations.shape}")
print(f"  df_conditions   : {df_conditions.shape}")
print(f"  raw_docs (JSONB): {len(raw_docs)} documents\n")
print("Sample Observations:")
print(df_observations[["patient_pseudo_id", "test_name", "value_num", "unit"]].head(5))

# %%% out

'''
    Local DataFrame shapes:
      df_patients     : (58, 3)
      df_observations : (50, 8)
      df_conditions   : (50, 6)
      raw_docs (JSONB): 160 documents
    
    Sample Observations:
      patient_pseudo_id  ...     unit
    0  a81d208becfeccca  ...     mg/L
    1  cb56a2387ef8b41d  ...    mg/dL
    2  73d8542f7a0df843  ...     mg/L
    3  23e63c60932efe21  ...  {score}
    4  05f93bdae4eb2828  ...  {score}
    
    [5 rows x 4 columns]
'''

# %%% export

from pathlib import Path

# 1. Define directory safely (no trailing slash needed)
dest_dir = Path(r"F:\OneDrive\MultiDimension\COMPUTER\data_science\job_4\interview\mini-pipeline")

# 2. Ensure the directory exists (prevents FileNotFoundError)
# dest_dir.mkdir(parents=True, exist_ok=True)

#---------------------

# 3. Export cleanly using the / operator to join paths
output_file = dest_dir / "df_observations.xlsx"
df_observations.to_excel(output_file, index=False, sheet_name="observations")


output_file = dest_dir / "df_patients.xlsx"
df_patients.to_excel(output_file, index=False, sheet_name="Patients")


output_file = dest_dir / "df_conditions.xlsx"
df_conditions.to_excel(output_file, index=False, sheet_name="Patients")

# %%% explore

df_patients.head()
    # Out[11]: 
    #   patient_pseudo_id   gender  birth_year
    # 0  23e63c60932efe21     male      2003.0
    # 1  ff850065b6cbcfbd  unknown      1980.0
    # 2  ecfff599981636d2     male      2003.0
    # 3  13b1b25c71cd5dde  unknown      1980.0
    # 4  8c3d36156da8c6d6     male      2013.0


list(df_observations.columns)
    # Out[15]: 
    # ['obs_id',
    #  'patient_pseudo_id',
    #  'effective_dt',
    #  'code_system',
    #  'loinc_code',
    #  'test_name',
    #  'value_num',
    #  'unit']

df_observations.iloc[:4 , :2]
    # Out[17]: 
    #                                               obs_id patient_pseudo_id
    # 0  site-benevento-calore-01-cadmium-dissolved-179...  a81d208becfeccca
    # 1          g018-c511d78d-345b-5d33-9c20-caf2118ba605  cb56a2387ef8b41d
    # 2  site-oslo-akerselva-01-zinc-dissolved-17908488...  73d8542f7a0df843
    # 3               8ee0da54-a6a8-4304-ab47-fd3af4f433bb  23e63c60932efe21




#%% 6. LOAD STRUCTURED TABLES & RAW JSONB INTO NEON POSTGRESQL
# ==============================================================================
# Goal: Push the 3 relational tables + 1 native JSONB table into cloud PostgreSQL.
#
# - pool_pre_ping=True : Automatically tests if Neon slept (auto-suspend) and
#                        reconnects cleanly instead of throwing a stale-socket error.
# - if_exists="replace": Overwrites the demo tables cleanly if you re-run this script.
# - engine.begin()     : Wraps SQL commands in an atomic ACID transaction (commits
#                        automatically on success, rolls back cleanly on any error).
# - CAST(:payload AS JSONB): Explicit PostgreSQL cast that avoids syntax collisions
#                        with SQLAlchemy's ':parameter' placeholders.

engine = create_engine(DB_URL, pool_pre_ping=True)

# 6A. Upload flattened relational tables via Pandas + SQLAlchemy
df_patients.to_sql("patients", engine, if_exists="replace", index=False)
df_observations.to_sql("observations", engine, if_exists="replace", index=False)
df_conditions.to_sql("conditions", engine, if_exists="replace", index=False)
print("Uploaded relational tables: patients, observations, conditions.")

# 6B. Create and populate the native PostgreSQL JSONB table in a single batch call
with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS raw_fhir_resources;"))
    conn.execute(text("""
        CREATE TABLE raw_fhir_resources (
            resource_id   TEXT PRIMARY KEY,
            resource_type TEXT NOT NULL,
            payload       JSONB NOT NULL
        );
    """))

    if raw_docs:
        # Passing the list of dicts (raw_docs) executes a fast batch insert (executemany)
        # instead of 100+ slow network round-trips. ON CONFLICT skips duplicate IDs safely.
        conn.execute(
            text("""
                INSERT INTO raw_fhir_resources (resource_id, resource_type, payload)
                VALUES (:resource_id, :resource_type, CAST(:payload AS JSONB))
                ON CONFLICT (resource_id) DO NOTHING;
            """),
            raw_docs,
        )

print("Uploaded native JSONB table: raw_fhir_resources.")

# %%% out

    # Uploaded relational tables: patients, observations, conditions.
    # Uploaded native JSONB table: raw_fhir_resources.


#%% 7. VERIFY LIVE ROW COUNTS DIRECTLY FROM NEON POSTGRESQL
# ==============================================================================
# Goal: Run a real SQL query against Neon to confirm all 4 cloud tables exist
#       and contain data before switching over to Preset (Apache Superset).

verification_sql = """
SELECT 'patients'           AS table_name, COUNT(*) AS row_count FROM patients
UNION ALL
SELECT 'observations'       AS table_name, COUNT(*) AS row_count FROM observations
UNION ALL
SELECT 'conditions'         AS table_name, COUNT(*) AS row_count FROM conditions
UNION ALL
SELECT 'raw_fhir_resources' AS table_name, COUNT(*) AS row_count FROM raw_fhir_resources;
"""

df_check = pd.read_sql(text(verification_sql), engine)
print("\nCloud PostgreSQL Verification (Neon):")
print(df_check.to_string(index=False))

# %%% out

'''
    Cloud PostgreSQL Verification (Neon):
            table_name  row_count
              patients         58
          observations         50
            conditions         50
    raw_fhir_resources        160
'''

# %%'

