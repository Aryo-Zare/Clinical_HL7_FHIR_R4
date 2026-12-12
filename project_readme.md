# Clinical HL7 FHIR R4 Secondary-Use Pipeline & BI Monitor

An end-to-end, reproducible clinical data engineering pipeline that ingests live **HL7 FHIR R4** resources, pseudonymizes patient identifiers for GDPR-aligned secondary use, persists both raw `JSONB` payloads and normalized relational tables in cloud **PostgreSQL (Neon)**, and serves an interactive **Apache Superset (Preset)** monitoring dashboard—exported declaratively as **YAML (BI-as-Code)** for version control.

---

## Architecture Overview

```text
[Public HAPI FHIR R4 API]
        │  (Python: requests, SHA-256 pseudonymization, JSON flattening)
        ▼
[Cloud PostgreSQL (Neon)]
   ├── raw_fhir_resources  (Native JSONB archive — zero data loss)
   ├── patients            (Pseudonymized demographics, birth_year coarsened)
   ├── observations        (LOINC-coded labs & vitals)
   └── conditions          (SNOMED CT / ICD-10 diagnoses)
        │  (SQLAlchemy live queries: CTEs, Window Functions, Regex date validation)
        ▼
[Apache Superset / Preset Cloud]
   ├── Virtual Dataset: fhir_clinical_observations
   ├── 4 Interactive Charts (KPI, Bar, Pie, Latest-Measurement Table)
   └── Declarative YAML Export (Version-controlled BI layer)
```

### Engineering Design Principles
* **Clear Separation of Concerns:** Python handles API ingestion, cryptographic pseudonymization, and schema flattening; PostgreSQL handles analytical joins, window functions, and live BI aggregations via SQLAlchemy (avoiding runtime Pandas bottlenecks).
* **Privacy by Design:** Direct FHIR patient references (`Patient/<id>`) are deterministically hashed with a salted **SHA-256** digest to preserve referential integrity across SQL `JOIN`s without exposing direct identifiers. Birth dates are coarsened to `birth_year`.
* **Hybrid Relational + `JSONB` Storage:** Flattened tables power sub-second SQL/BI queries, while `raw_fhir_resources` retains the untouched FHIR `JSONB` payload for auditability and future attribute extraction.
* **Thin, Version-Controlled BI Layer:** Business logic lives in version-controlled SQL rather than GUI "ClickOps." The Superset dashboard, chart definitions, and native filters are exported as YAML so the entire visualization layer can be reproduced programmatically.

---

## Interactive Dashboard Preview

### 1. Unfiltered Ingestion View (Ontology Audit)
Shows all ingested FHIR `Observation` records from the public sandbox, immediately surfacing real-world data quality issues—such as non-clinical test payloads (`cadmium_dissolved`, custom URLs) mixed with valid clinical entries.

![Unfiltered Clinical FHIR Dashboard](assets/dashboard_unfiltered.png)

### 2. Live SQL-Filtered Clinical Cohort (`http://loinc.org` + `male`)
Applying native Superset filters triggers live SQL queries against PostgreSQL, isolating pure LOINC-coded clinical measurements (e.g., *Cardiac Troponin T*, *Pain severity*, *IgE Serum*) and recalculating the distinct pseudonymized patient KPI dynamically.

![LOINC Filtered Clinical FHIR Dashboard](assets/dashboard_loinc_filtered.png)

---

## Repository Structure

```text
.
├── README.md
├── assets/
│   ├── dashboard_unfiltered.png           # Raw ingestion audit view
│   └── dashboard_loinc_filtered.png       # Live SQL-filtered LOINC cohort
├── src/
│   └── fhir_to_postgres.py                # FHIR R4 ingestion, SHA-256 hashing & DB load
├── sql/
│   ├── 01_query_fhir_jsonb.sql            # Direct PostgreSQL JSONB path extraction
│   ├── 02_patient_observation_summary.sql # LEFT JOIN & conditional aggregation
│   └── 03_clinical_observations_view.sql  # CTE + ROW_NUMBER() window function dataset
└── superset/
    └── clinical_fhir_dashboard_export.zip # Declarative Superset YAML export
```

---

## Key Technical Highlights

* **Handling Real-World FHIR Messiness:** FHIR allows partial dates (`YYYY` or `YYYY-MM`) and optional nested `coding` arrays. The SQL layer validates dates via PostgreSQL regex (`^\d{4}-\d{2}-\d{2}`) before casting, and uses `COALESCE` fallbacks for missing display labels.
* **Recency Deduplication:** Uses a `ROW_NUMBER() OVER (PARTITION BY patient_pseudo_id, test ORDER BY effective_dt DESC NULLS LAST)` window function to flag each patient's latest measurement per clinical test.
* **Modern Driver Stack:** Built on **Python 3.13**, **SQLAlchemy 2.1+**, and **Psycopg 3** (`psycopg[binary]`) over SSL (`sslmode=require`).

---

## How to Reproduce Locally

1. **Install dependencies:**
   ```bash
   pip install requests pandas sqlalchemy "psycopg[binary]"
   ```
2. **Set your PostgreSQL connection string as an environment variable** *(never hardcode credentials)*:
   ```bash
   # PowerShell (Windows)
   $env:DATABASE_URL="postgresql://<user>:<password>@<host>/<db>?sslmode=require"

   # Bash (Linux/macOS)
   export DATABASE_URL="postgresql://<user>:<password>@<host>/<db>?sslmode=require"
   ```
3. **Run the ingestion pipeline:**
   ```bash
   python src/fhir_to_postgres.py
   ```
4. **Restore the dashboard in Apache Superset / Preset:**
   Import `superset/clinical_fhir_dashboard_export.zip` via **Dashboards → Import dashboard** and point it to your PostgreSQL database connection.