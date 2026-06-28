# Voovoo — End-to-End ARR & Revenue Analytics Platform

A production-style analytics platform that ingests Salesforce-style CRM + billing
data into a cloud data warehouse, transforms it into a **tested, documented
star-schema semantic layer with dbt**, computes SaaS revenue metrics
(ARR, NRR/GRR, churn, and a reconciling ARR waterfall) with SQL window functions,
and surfaces it through a **Power BI** report — with governance: RBAC, row-level
security, lineage, and a data dictionary.

> Built to demonstrate Data Engineer / Analytics Engineer skills end to end:
> ELT into a cloud DW, advanced SQL, dimensional modeling, Power BI + DAX, data
> quality testing, and data governance.

---

## What's inside

| Area | Highlights |
|---|---|
| **Data Engineering** | dbt ELT: staging → intermediate → marts; 59 automated tests; column-level lineage |
| **SQL** | Window functions (`LAG`, running aggregates), date-spine ARR snapshot, change classification |
| **Modeling** | Star schema — 3 facts, 3 dimensions, surrogate keys, FK integrity tests |
| **BI** | Power BI star model, optimized DAX (ARR, NRR, GRR, churn, MoM/YoY), exec + self-serve pages |
| **Governance** | Snowflake RBAC, PII masking, Power BI RLS, data dictionary, lineage |
| **Domain** | SaaS ARR / revenue retention — the metrics a finance/RevOps team lives by |

---

## Architecture

```
Data Generator (Python) ──► RAW ──► STAGING ──► INTERMEDIATE ──► MARTS ──► Power BI
   Salesforce-style CSVs    seeds    (views)     (ephemeral)     (tables)   exec + explore
                                   └──────────────── dbt Core ────────────────┘
                                       59 tests · docs · lineage
```

Full diagram and rationale: [docs/architecture.md](docs/architecture.md).
Develops locally on **DuckDB** (zero signup, fully reproducible); deploys to
**Snowflake** via the included profile + RBAC scripts.

---

## Results (default run: 200 accounts × 36 months, seed 42)

- **~$8.4M** ending ARR across **143** active accounts at the latest month.
- **59/59** dbt tests pass, including two singular tests that prove the **ARR
  waterfall reconciles to zero variance** every month.
- Pipeline builds in **< 1 second** on DuckDB (11 models).

| Metric | Value |
|---|---|
| Models | 11 (5 staging, 2 intermediate, 6 marts*) |
| Tests | 59 (not_null, unique, relationships, accepted_values, ranges, 2 singular) |
| Seeds | 5 sources, ~5.8k rows |

\* dimensions + facts; intermediates are ephemeral.

---

## Quickstart

```bash
# 1. Environment
python -m venv .venv
.venv/Scripts/activate        # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

# 2. Generate synthetic source data into dbt/seeds/
cd data-generator
python generate.py --accounts 200 --start 2022-01 --months 36 --seed 42

# 3. Build + test the warehouse (DuckDB, local)
cd ../dbt
dbt deps
dbt seed  --profiles-dir .
dbt run   --profiles-dir .
dbt test  --profiles-dir .          # expect PASS=59

# 4. Explore lineage + docs
dbt docs generate --profiles-dir .
dbt docs serve    --profiles-dir .  # opens the lineage graph

# 5. Build the Power BI report
#    follow powerbi/README.md (connect, model, paste measures.dax, build pages)
```

To target Snowflake instead: set the `SNOWFLAKE_*` env vars, run
[governance/snowflake_rbac.sql](governance/snowflake_rbac.sql), then add
`--target snowflake` to the dbt commands.

---

## Repository layout

```
voovoo/
├── PRD.md                     # the product requirements doc this was built from
├── data-generator/           # Python synthetic data generator (M2)
├── dbt/
│   ├── models/
│   │   ├── staging/          # stg_salesforce__* (M3)
│   │   ├── intermediate/     # int_subscription_monthly, int_arr_changes (M4)
│   │   └── marts/            # dim_*, fct_* star schema (M4)
│   └── tests/                # ARR waterfall reconciliation tests (M5)
├── powerbi/                  # DAX measures + build guide (M6)
├── governance/              # Snowflake RBAC, Power BI RLS (M7)
└── docs/                    # architecture, data dictionary, governance, screenshots
```

---

## Key metric definitions

| Metric | Definition |
|---|---|
| ARR | MRR × 12 |
| Net New ARR | New + Expansion − Contraction − Churned |
| GRR | (Starting − Contraction − Churned) / Starting |
| NRR | (Starting + Expansion − Contraction − Churned) / Starting |

Full dictionary: [docs/data_dictionary.md](docs/data_dictionary.md).
The ARR waterfall guarantee — `Ending = Starting + New + Expansion − Contraction
− Churned` — is enforced by `dbt/tests/assert_arr_waterfall_reconciles.sql`.

---

## Screenshots

Add images to [docs/screenshots/](docs/screenshots/) and embed here:
`dbt_lineage.png`, `arr_waterfall.png`, `exec_dashboard.png`, `explore_page.png`.

---

## Resume bullets

- Built an end-to-end ELT pipeline ingesting Salesforce-style CRM/billing data
  into a cloud warehouse (Snowflake/DuckDB), modeled with **dbt** into a tested,
  documented **star-schema** semantic layer (11 models, 59 tests).
- Engineered **ARR/NRR/GRR** and a reconciling **ARR waterfall** using SQL window
  functions; added a data-quality test guaranteeing **zero variance** across 36
  monthly periods.
- Delivered a **Power BI** executive dashboard with optimized DAX and
  **row-level security**, backed by a reusable semantic layer that reduces ad-hoc
  reporting.
- Implemented **data governance**: least-privilege Snowflake RBAC, PII masking,
  column-level lineage (dbt docs), and a published data dictionary.

---

## Next: PipelineCopilot
The companion project layers **AI/agentic tooling** (LLM schema documenter,
NL→SQL agent, automated data-quality proposals) on top of this warehouse.
