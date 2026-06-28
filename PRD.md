# Voovoo — Product Requirements Document (PRD)

**An End-to-End ARR & Revenue Analytics Platform**

> Portfolio project engineered to demonstrate Data Engineer / Analytics Engineer capabilities for enterprise finance-software roles (e.g., insightsoftware Enterprise Data team).

---

## 0. How to Use This PRD with Claude

This document is structured for **incremental, goal-driven building**. Each milestone (M1–M8) is a self-contained deliverable with explicit acceptance criteria. When working with Claude:

- Tackle one milestone at a time. Paste the milestone section as your goal.
- Each milestone ends in a **demoable artifact** (data, model, dashboard, doc).
- Acceptance criteria are written as checklists so you can verify "done."
- The "Claude prompt starters" in each milestone are ready-to-use kickoffs.

**Definition of done for the whole project:** A recruiter/hiring manager can clone the repo, read the README, see architecture + screenshots, and understand that you built a production-style revenue analytics platform from raw CRM data to an executive Power BI dashboard, with tests, docs, lineage, and security.

---

## 1. Overview

### 1.1 Problem Statement
SaaS finance and RevOps teams need a single, trusted view of recurring revenue: how much ARR exists, how it's changing (new, expansion, contraction, churn), and how well the company retains revenue (NRR/GRR). This data typically originates in a CRM (Salesforce) and a billing system, lands fragmented, and requires modeling before it's analyst-ready.

### 1.2 Solution
Voovoo is an end-to-end analytics platform that:
1. Ingests Salesforce-style CRM + billing data into a cloud data warehouse (EL).
2. Transforms raw data into a tested, documented star-schema semantic layer using dbt (T).
3. Computes ARR, NRR/GRR, churn, and an ARR waterfall via SQL window functions.
4. Surfaces insights through a performant Power BI report with clean DAX measures.
5. Enforces governance: RBAC, row-level security, lineage, and a data dictionary.

### 1.3 Goals
- Demonstrate end-to-end ownership of a data pipeline (source → warehouse → model → BI).
- Showcase strong SQL (window functions, complex joins, optimization) and dimensional modeling.
- Prove Power BI + DAX proficiency on real SaaS finance metrics.
- Establish governance and security practices recruiters recognize as production-grade.

### 1.4 Non-Goals
- Real customer data (synthetic only).
- Real-time streaming (batch/scheduled is sufficient).
- Multi-cloud portability (pick one warehouse).
- Building the AI tooling — that is the separate "PipelineCopilot" project (Project 2), which consumes this warehouse.

### 1.5 Success Metrics (for the portfolio)
- ✅ Reproducible from a single README.
- ✅ All dbt tests pass in a clean run.
- ✅ Power BI report loads in < 3s on the published model.
- ✅ ARR waterfall reconciles: `Starting ARR + New + Expansion − Contraction − Churn = Ending ARR` (zero variance).
- ✅ Lineage graph + data dictionary published.

---

## 2. Target Audience & Personas

| Persona | Need | Voovoo delivers |
|---|---|---|
| CFO / VP Finance | "What's our ARR and is it growing?" | Executive ARR & NRR dashboard |
| RevOps Analyst | "Which segments are churning?" | Self-serve explore page + semantic layer |
| Data Engineer (you) | "Maintainable, tested pipeline" | dbt models, tests, docs, lineage |
| Hiring Manager | "Can this person do the job?" | The whole repo + README |

---

## 3. Technical Architecture

```
                    ┌─────────────────────┐
                    │  Data Generator      │  Python (Faker)
                    │  (Salesforce-style)  │  Accounts, Opps,
                    └──────────┬──────────┘  Subscriptions, Invoices
                               │ CSV / seed
                               ▼
                    ┌─────────────────────┐
   EL (ingest) ────▶│  Cloud Data         │  Snowflake (trial)
   Fivetran/        │  Warehouse — RAW    │  or BigQuery (free tier)
   Airbyte/seed     └──────────┬──────────┘
                               │
                               ▼
                    ┌─────────────────────┐
   T (transform) ──▶│  dbt                │  staging → intermediate
                    │                     │  → marts (star schema)
                    └──────────┬──────────┘  + tests + docs
                               │
                               ▼
                    ┌─────────────────────┐
   BI ─────────────▶│  Power BI           │  Star model, DAX,
                    │  (Desktop/Service)  │  RLS, exec + explore
                    └─────────────────────┘
```

### 3.1 Stack Decisions

| Layer | Choice | Why / Free option |
|---|---|---|
| Warehouse | **Snowflake** (default) or BigQuery | Snowflake 30-day trial ($400 credit); BigQuery 1TB/mo free |
| Ingestion | dbt **seeds** (MVP) → Fivetran/Airbyte (stretch) | Seeds need no external account; Fivetran free tier for the "EL" story |
| Transform | **dbt Core** | Free, industry standard, gives tests + docs + lineage |
| BI | **Power BI Desktop** | Free; Power BI Service free for publishing screenshots |
| Orchestration | dbt Cloud free dev or GitHub Actions (stretch) | Demonstrates scheduling |
| Language | SQL + Python (generator) | Core JD skills |

> **Decision rule:** Default to Snowflake. If you don't want to manage a trial expiry, use BigQuery free tier (no expiry). The dbt project should be warehouse-agnostic where practical (use dbt macros / `dbt_utils`).

---

## 4. Data Model

### 4.1 Source (RAW) Objects — Salesforce-style

| Object | Key columns | Notes |
|---|---|---|
| `raw_accounts` | account_id, name, industry, segment, region, created_date | segment ∈ {SMB, Mid-Market, Enterprise} |
| `raw_opportunities` | opp_id, account_id, stage, amount, close_date, type | type ∈ {New Business, Renewal, Upsell, Downsell} |
| `raw_subscriptions` | subscription_id, account_id, product_id, mrr, start_date, end_date, status | status ∈ {active, churned, paused} |
| `raw_products` | product_id, product_name, list_price, product_family | |
| `raw_invoices` | invoice_id, account_id, subscription_id, amount, invoice_date, paid_date | |

### 4.2 Staging Layer (`stg_`)
1:1 with sources. Cleans types, renames to conventions, casts dates, standardizes enums. No business logic.

### 4.3 Intermediate Layer (`int_`)
- `int_subscription_monthly` — explode each subscription into one row per active month (the spine for ARR snapshots).
- `int_arr_changes` — month-over-month MRR delta per account, classified as New / Expansion / Contraction / Churn / Reactivation.

### 4.4 Marts Layer (Star Schema)

**Facts**
- `fct_subscription_events` — grain: one row per subscription change event.
- `fct_arr_snapshot` — grain: one row per account per month with MRR/ARR + change category.
- `fct_invoices` — grain: one row per invoice.

**Dimensions**
- `dim_account` (segment, industry, region, SCD-lite)
- `dim_product` (family, list price)
- `dim_date` (full calendar, fiscal periods)

### 4.5 Naming Conventions (enforce in `schema.yml`)
- Layers: `stg_<source>__<entity>`, `int_<concept>`, `fct_<grain>`, `dim_<entity>`.
- Keys: `<entity>_id` (natural), `<entity>_sk` (surrogate, generated via `dbt_utils.generate_surrogate_key`).
- Booleans: `is_<x>` / `has_<x>`. Dates: `<event>_date`. Timestamps: `<event>_at`.
- Measures in Power BI: `[ARR]`, `[Net New ARR]`, prefixed measures table.

---

## 5. Core Metrics & SQL Logic

### 5.1 Metric Definitions

| Metric | Definition |
|---|---|
| MRR | Monthly recurring revenue per active subscription |
| ARR | MRR × 12 |
| New ARR | ARR from accounts with no prior-month ARR |
| Expansion ARR | Positive MRR delta from existing accounts |
| Contraction ARR | Negative MRR delta (still active) |
| Churned ARR | ARR lost from accounts going to $0 |
| Gross Revenue Retention (GRR) | (Starting ARR − Contraction − Churn) / Starting ARR |
| Net Revenue Retention (NRR) | (Starting ARR + Expansion − Contraction − Churn) / Starting ARR |
| Logo Churn | Count of accounts churned / starting active accounts |

### 5.2 Key SQL Techniques to Showcase
- **Window functions:** `LAG()` for prior-month MRR, `SUM() OVER` for running ARR, `FIRST_VALUE()` for cohort start.
- **Date spine:** generate month series and cross-join to subscriptions (`dbt_utils.date_spine`).
- **Conditional aggregation** for the change classification (CASE → category).
- **Cohort retention** matrix (signup-month cohorts vs. months-since).

### 5.3 The ARR Waterfall (centerpiece)
For each month: `Starting ARR → + New → + Expansion → − Contraction → − Churn → = Ending ARR`. Must reconcile exactly to the next month's Starting ARR.

---

## 6. Milestones

### M1 — Repo & Environment Setup
**Deliverable:** Initialized repo, warehouse connection, dbt project skeleton.
- [ ] Git repo with `/data-generator`, `/dbt`, `/powerbi`, `/docs`, README stub.
- [ ] Warehouse account created (Snowflake trial or BigQuery project).
- [ ] `dbt init`, `profiles.yml` connecting to warehouse, `dbt debug` passes.
- [ ] `dbt_utils` + `codegen` packages installed.

**Claude prompt starter:** *"Scaffold a dbt Core project targeting [Snowflake/BigQuery] with staging/intermediate/marts folders, dbt_utils installed, and a working profiles.yml template. Generate the folder structure and a README stub."*

---

### M2 — Synthetic Data Generator
**Deliverable:** Python generator producing realistic, internally-consistent CSVs.
- [ ] Generates the 5 RAW objects with referential integrity.
- [ ] Realistic dynamics: new business, renewals, upsells, downsells, churn, reactivation.
- [ ] Configurable: # accounts, time range (e.g., 3 years), churn/expansion rates.
- [ ] Output loads into warehouse as `raw_*` (via dbt seeds or COPY/load).
- [ ] Data covers edge cases: mid-month starts, partial churn, paused subs.

**Acceptance:** Loading the data and summing latest-month MRR yields a sensible total; no orphan foreign keys.

**Claude prompt starter:** *"Write a configurable Python (Faker) generator for Salesforce-style SaaS data: accounts, opportunities, subscriptions, products, invoices. Ensure referential integrity and realistic ARR dynamics (new/expansion/contraction/churn) over 36 months. Output CSVs ready for dbt seeds."*

---

### M3 — Staging Layer
**Deliverable:** `stg_` models 1:1 with sources, typed and standardized.
- [ ] One staging model per source, following naming conventions.
- [ ] Type casting, enum standardization, date parsing.
- [ ] `schema.yml` with descriptions + basic tests (not_null, unique on keys).
- [ ] `dbt build` green.

**Claude prompt starter:** *"Generate dbt staging models and schema.yml for these 5 raw sources [paste schema]. Apply naming conventions, cast types, add not_null/unique tests, and write column descriptions."*

---

### M4 — Intermediate & Marts (Star Schema)
**Deliverable:** Dimensional model + ARR snapshot logic.
- [ ] `dim_date`, `dim_account`, `dim_product` built.
- [ ] `int_subscription_monthly` date-spine spine model.
- [ ] `int_arr_changes` with New/Expansion/Contraction/Churn classification (window functions).
- [ ] `fct_arr_snapshot`, `fct_subscription_events`, `fct_invoices`.
- [ ] Relationship tests (every fact FK resolves to a dim).

**Acceptance:** ARR waterfall reconciles month-to-month with zero variance.

**Claude prompt starter:** *"Build dbt intermediate + mart models for a monthly ARR snapshot star schema. Use a date spine to create one row per account per active month, then LAG() MRR to classify each month's change as New/Expansion/Contraction/Churn/Reactivation. Include surrogate keys and relationship tests."*

---

### M5 — Tests, Docs & Lineage
**Deliverable:** Production-grade data quality + documentation.
- [ ] Generic + singular tests (e.g., waterfall reconciliation test, MRR ≥ 0).
- [ ] `dbt docs generate` produces lineage graph (screenshot for README).
- [ ] Every model + key column documented.
- [ ] A custom data-quality test asserting waterfall reconciliation.

**Claude prompt starter:** *"Add dbt tests covering data quality for the ARR models, including a singular test that asserts the ARR waterfall reconciles each month. Document all models and columns. Generate dbt docs."*

---

### M6 — Power BI Semantic Model & Dashboard
**Deliverable:** Published Power BI report.
- [ ] Import marts into Power BI; build star-schema model (no bidirectional/circular rels).
- [ ] DAX measures: `[ARR]`, `[Net New ARR]`, `[Expansion ARR]`, `[Churned ARR]`, `[NRR]`, `[GRR]`, `[Logo Churn]`, time-intelligence (MoM, YoY).
- [ ] **Executive page:** ARR trend, ARR waterfall, NRR/GRR cards, churn.
- [ ] **Self-serve explore page:** slicers by segment/region/product.
- [ ] Performance: measures use variables; model uses proper relationships; report < 3s.

**Acceptance:** Power BI ARR totals match warehouse `fct_arr_snapshot` exactly.

**Claude prompt starter:** *"Give me the DAX for SaaS revenue measures (ARR, Net New ARR, Expansion, Contraction, Churned ARR, NRR, GRR, Logo Churn, MoM/YoY) against a star schema with fct_arr_snapshot + dim_date/dim_account/dim_product. Optimize using VAR and avoid bidirectional relationships."*

---

### M7 — Governance & Security
**Deliverable:** RBAC + row-level security + data dictionary.
- [ ] Warehouse roles: `analyst` (read marts) vs `admin` (all). Documented grants.
- [ ] Power BI row-level security (e.g., region-restricted role) demonstrated.
- [ ] Data dictionary (markdown or generated) covering every mart column + metric definitions.
- [ ] Lineage screenshot + governance notes in `/docs`.

**Claude prompt starter:** *"Write [Snowflake/BigQuery] RBAC setup creating analyst vs admin roles with least-privilege grants on the marts schema, plus a Power BI RLS role restricting by region. Generate a markdown data dictionary from the dbt schema.yml."*

---

### M8 — README, Screenshots & Storytelling
**Deliverable:** Recruiter-ready repo.
- [ ] README: problem, architecture diagram, stack, how-to-run, screenshots.
- [ ] Embedded ARR waterfall + dashboard screenshots.
- [ ] Highlights section with resume-ready bullets + metrics.
- [ ] "What I'd do next" (links to Project 2 — PipelineCopilot).

**Claude prompt starter:** *"Write a recruiter-facing README for Voovoo: problem statement, architecture diagram (ASCII or mermaid), stack table, setup steps, screenshots placeholders, and 4 resume bullets quantifying impact."*

---

## 7. Stretch Goals (post-MVP)
- Replace seeds with real **Fivetran/Airbyte** ingestion for the authentic "EL" story.
- **GitHub Actions** CI: run `dbt build` on PR.
- **Cohort retention heatmap** in Power BI.
- **Incremental models** in dbt for the snapshot (performance story).
- Slowly Changing Dimension (Type 2) on `dim_account` segment changes.

---

## 8. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Snowflake trial expires | Use BigQuery free tier (no expiry) or export final state + screenshots before expiry |
| Synthetic data looks fake | Tune distributions; base churn/expansion rates on public SaaS benchmarks (NRR ~110%, churn ~1%/mo) |
| Waterfall doesn't reconcile | Build the reconciliation dbt test early (M5) and treat failures as blocking |
| Power BI totals ≠ warehouse | Validate measures against SQL queries before publishing |
| Scope creep | Ship MVP (seeds, not Fivetran) first; stretch goals are optional |

---

## 9. Resume Bullets (fill in after build)
- Built an end-to-end ELT pipeline ingesting Salesforce-style CRM/billing data into [Snowflake/BigQuery], modeled with dbt into a tested star-schema semantic layer.
- Engineered ARR/NRR/GRR and an ARR waterfall using SQL window functions; added a reconciliation test guaranteeing zero variance across 36 monthly periods.
- Delivered a performant Power BI executive dashboard (<3s load) with optimized DAX and row-level security, reducing ad-hoc reporting via a reusable semantic layer.
- Implemented data governance: RBAC roles, lineage tracking (dbt docs), and a published data dictionary.

---

## 10. Glossary
- **ARR / MRR** — Annual / Monthly Recurring Revenue.
- **NRR / GRR** — Net / Gross Revenue Retention.
- **ELT** — Extract, Load, Transform (transform in-warehouse).
- **Star schema** — Fact tables surrounded by dimension tables.
- **RLS** — Row-Level Security.
- **SCD** — Slowly Changing Dimension.
