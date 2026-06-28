# Voovoo — Project Guide, System Design & Interview Prep

A complete walkthrough of what every part of Voovoo does, why it was built that
way, the threats considered and how they were handled, and a bank of likely
interview questions with strong answers. Everything here maps to code that
actually runs (`dbt build` → 75/75 nodes pass, ARR waterfall reconciles to zero
variance).

---

## Table of contents
1. [One-paragraph pitch](#1-one-paragraph-pitch)
2. [System design — what every part does](#2-system-design--what-every-part-does)
3. [Data flow, layer by layer](#3-data-flow-layer-by-layer)
4. [The ARR waterfall — the math](#4-the-arr-waterfall--the-math)
5. [Design decisions & rationale](#5-design-decisions--rationale)
6. [Threats, risks & how they were handled](#6-threats-risks--how-they-were-handled)
7. [Interview questions & answers](#7-interview-questions--answers)
8. [Trade-offs & what I'd do next](#8-trade-offs--what-id-do-next)

---

## 1. One-paragraph pitch

> Voovoo is an end-to-end SaaS revenue analytics platform. It generates
> Salesforce-style CRM and billing data, lands it in a cloud data warehouse,
> and uses **dbt** to transform it through staging → intermediate → marts into a
> tested, documented **star schema**. SQL window functions compute a monthly ARR
> snapshot and classify every account-month as New, Expansion, Contraction,
> Churn, or Reactivation, which powers an **ARR waterfall** that reconciles to
> zero variance. **Power BI** sits on top with optimized DAX (ARR, NRR, GRR,
> churn) and row-level security. The whole thing runs locally on DuckDB for
> reproducibility and deploys to Snowflake with least-privilege RBAC.

---

## 2. System design — what every part does

```
Data Generator ──► RAW (seeds) ──► STAGING ──► INTERMEDIATE ──► MARTS ──► Power BI
   Python/Faker      5 tables       views       ephemeral       tables    DAX + RLS
                                  └────────────── dbt Core ──────────────┘
                                      59 tests · docs · lineage
```

### 2.1 Data Generator (`data-generator/generate.py`)
- **What it does:** Produces five CSVs (`raw_accounts`, `raw_products`,
  `raw_subscriptions`, `raw_opportunities`, `raw_invoices`) with realistic SaaS
  dynamics — new business, expansion (add-on subscriptions), contraction
  (dropped add-ons), churn, and annual renewals.
- **How:** For each account it picks a segment (weighted: 60% SMB, 30%
  Mid-Market, 10% Enterprise), assigns a base MRR, then walks month by month
  rolling against segment-specific churn/expansion/contraction probabilities.
  Subscription start/end dates land on month boundaries so MRR aggregates cleanly.
- **Why it exists:** No real customer data is available (or appropriate). A
  deterministic generator (`--seed`) makes the project fully reproducible and lets
  me control the revenue dynamics I want to demonstrate.
- **Key detail:** Referential integrity is guaranteed at generation time (every
  invoice points to a real subscription and account). Verified: zero orphan FKs.

### 2.2 RAW layer (dbt seeds)
- **What it does:** The CSVs are loaded as `raw_*` tables via `dbt seed`.
- **Production analogue:** In a real deployment these tables are landed by
  **Fivetran/Airbyte** from the Salesforce and billing APIs. Seeds stand in for
  that "EL" so the project runs without external accounts.

### 2.3 STAGING layer (`models/staging/stg_salesforce__*`)
- **What it does:** One view per source, 1:1 with the raw table. Casts types,
  renames to conventions (`type` → `opportunity_type`), standardizes enums, and
  safely parses nullable dates (`try_cast(nullif(end_date,'') as date)`).
- **Rule:** No business logic here — staging is purely cleaning. This keeps the
  transformation auditable and each layer single-purpose.
- **Materialized as views:** cheap, always fresh, no storage cost.

### 2.4 INTERMEDIATE layer (`models/intermediate/`)
- `int_subscription_monthly` — explodes each subscription into one row per active
  month using a date spine. A subscription is active in month *m* when
  `start_date <= m AND (end_date IS NULL OR end_date > m)`.
- `int_arr_changes` — aggregates to account-month, builds a **dense grid** (every
  month from an account's signup through the global last month, zero-filled), then
  uses `LAG()` to get prior-month MRR and a `CASE` to classify the change.
- **Materialized as ephemeral:** these are CTEs compiled into the marts at build
  time — no physical tables to manage, no stale intermediate state.

### 2.5 MARTS layer (`models/marts/`) — the star schema
- **Dimensions:** `dim_account` (segment, region, industry), `dim_product`,
  `dim_date` (calendar). Each has a surrogate key via
  `dbt_utils.generate_surrogate_key`.
- **Facts:**
  - `fct_arr_snapshot` (grain: account × month) — the centerpiece. Carries `mrr`,
    `arr`, `prev_arr`, `arr_change`, `change_category`, and pre-computed waterfall
    buckets (`new_arr`, `expansion_arr`, `contraction_arr`, `churned_arr`).
  - `fct_subscription_events` (grain: opportunity) — New Business/Renewal/Upsell/Downsell/Churn.
  - `fct_invoices` (grain: invoice line) — billing + paid status.
- **Materialized as tables:** fast for BI, queried repeatedly.

### 2.6 Testing & docs (dbt)
- 59 tests: `not_null`, `unique`, `relationships` (FK integrity),
  `accepted_values` (enums), `accepted_range` (no negative MRR/ARR), plus **two
  singular tests** that enforce business invariants (waterfall reconciliation and
  the starting=prior-ending handoff).
- `dbt docs generate` produces column-level lineage.

### 2.7 BI layer (`powerbi/`)
- DAX measures on the star model: `ARR`, `Net New ARR`, `NRR`, `GRR`,
  `Logo Churn Rate`, MoM/YoY time intelligence.
- Single-direction relationships from dims to facts; `dim_date` marked as the
  date table. Exec page + self-serve explore page.

### 2.8 Governance (`governance/`)
- Snowflake RBAC: `TRANSFORMER` (dbt read/write) vs `ANALYST` (read-only on MARTS
  only), with `FUTURE GRANTS` and a PII masking policy on `account_name`.
- Power BI RLS restricting users to their region (static + dynamic patterns).

---

## 3. Data flow, layer by layer

A single account's journey:

1. **Generator** creates account `A00042` (Enterprise, EMEA), a Core Platform sub
   at $12,000 MRR starting 2022-03, an Upsell add-on in 2022-09, and a churn in
   2024-06.
2. **RAW** holds those rows verbatim in `raw_subscriptions` / `raw_opportunities`.
3. **Staging** types and cleans them (`mrr` → double, `end_date` → date or null).
4. **`int_subscription_monthly`** emits one row per active month per subscription.
5. **`int_arr_changes`** sums to account-month, so 2022-09 shows MRR jump →
   `Expansion`; 2024-06 shows MRR → 0 → `Churn`.
6. **`fct_arr_snapshot`** annualizes (×12) and fills the waterfall buckets.
7. **Power BI** sums those buckets into the ARR waterfall and NRR for EMEA
   Enterprise.

---

## 4. The ARR waterfall — the math

For each account-month I compute `mrr_change = mrr − prev_mrr`, then bucket it:

| Category | Condition | Bucket |
|---|---|---|
| New | prev=0, curr>0, no prior history | `new_arr = change×12` |
| Reactivation | prev=0, curr>0, had prior history | `new_arr` |
| Expansion | prev>0, curr>prev | `expansion_arr = change×12` |
| Contraction | prev>0, 0<curr<prev | `contraction_arr = −change×12` |
| Churn | prev>0, curr=0 | `churned_arr = −change×12` |
| No Change | curr=prev | 0 |

Because buckets are derived **directly from `mrr_change`**, this identity holds by
construction for every row:

```
arr_change = new_arr + expansion_arr − contraction_arr − churned_arr
```

Summing across accounts in a month:

```
Σ(curr) = Σ(prev) + Σ(change)
Ending ARR = Starting ARR + New + Expansion − Contraction − Churned
```

**Why this matters:** reconciliation is guaranteed in SQL, not patched in the BI
tool. The test `assert_arr_waterfall_reconciles` fails the build if any month's
variance exceeds 1 cent. This is the single most important correctness property of
the project.

---

## 5. Design decisions & rationale

| Decision | Why | Alternative rejected |
|---|---|---|
| **DuckDB for dev, Snowflake for prod** | Anyone can clone and run it free in seconds; Snowflake profile + RBAC show the real cloud path | Snowflake-only (trial expires, not reproducible by a reviewer) |
| **dbt for transformation** | Industry standard; gives tests, docs, lineage, and modular SQL for free | Hand-written SQL scripts (no testing/lineage), stored procs (not portable) |
| **Star schema (Kimball)** | BI tools and DAX are optimized for star schemas; simple for analysts | One Big Table (worse for slicing/reuse), full 3NF (too many joins for BI) |
| **Pre-compute waterfall buckets in SQL** | Guarantees reconciliation and keeps DAX trivial | Compute in DAX (fragile, hard to test, slow) |
| **Ephemeral intermediates** | No stale physical state; logic composes into marts | Tables (extra storage + orchestration), views (re-run heavy logic) |
| **Surrogate keys** | Decouple the model from source natural keys; standard for SCDs later | Natural keys only (brittle if source keys change) |
| **Single-direction PBI relationships** | Avoids ambiguous filter paths and performance traps | Bidirectional (ambiguity, slow) |
| **Dense account-month grid** | Needed to detect churn (a month with *no* rows) | Sparse rows (churn is invisible — you can't LAG to a missing row) |
| **Staging = cleaning only, no logic** | Auditable, single-purpose layers | Logic in staging (hard to trace, mixes concerns) |
| **Deterministic generator (seed)** | Reproducible results and tests | Random each run (tests/screenshots wouldn't be stable) |

---

## 6. Threats, risks & how they were handled

| Threat / risk | Impact | Mitigation in Voovoo |
|---|---|---|
| **ARR waterfall doesn't reconcile** | Numbers nobody trusts | Buckets derived from `mrr_change` (reconcile by construction) + a blocking singular test |
| **Churn goes undetected** | Overstated ARR | Dense account-month grid zero-fills inactive months so `LAG` sees the drop to 0 |
| **Orphan foreign keys** | Broken joins, wrong totals | Integrity enforced at generation time + `relationships` tests in dbt |
| **Negative / garbage MRR** | Impossible revenue | `accepted_range` (min 0) and `not_null` tests on `mrr`/`arr` |
| **Nullable dates break casting** | Pipeline failure | `try_cast(nullif(col,'') as date)` — safe parsing of empty/`null` end/paid dates |
| **Snowflake trial expires** | Reviewer can't run it | DuckDB default target; project is fully runnable offline |
| **PII exposure (account names)** | Privacy/compliance | Snowflake masking policy redacts `account_name` for the `ANALYST` role |
| **Over-broad data access** | Analysts seeing raw/PII | Least-privilege RBAC: `ANALYST` can read MARTS only, never RAW/STAGING |
| **Cross-region data leakage** | Users seeing other regions | Power BI row-level security on `dim_account[region]` |
| **Power BI ≠ warehouse totals** | Conflicting reports | Validation step: PBI ARR card must equal `SELECT SUM(arr)` from the warehouse |
| **Slow reports** | Poor adoption | Star schema, single-direction relationships, pre-aggregated buckets, `VAR` in DAX |
| **Float rounding in reconciliation** | False test failures | 1-cent tolerance in the reconciliation test |
| **Schema drift from source** | Silent breakage | dbt tests + `accepted_values` catch unexpected enum/values on every run; in prod this gates CI |
| **AI-generated SQL is wrong** | Bad data in prod | (Companion project) human-in-the-loop validation; here, every model is tested before it's trusted |

---

## 7. Interview questions & answers

### SQL

**Q: Walk me through how you calculate ARR change month over month.**
A: I build a dense grid of every account × every month from signup onward,
left-joining actual MRR (zero-filling gaps). Then `LAG(mrr) OVER (PARTITION BY
account ORDER BY month)` gives prior-month MRR. `mrr - prev_mrr` is the change,
and a `CASE` classifies it as New/Expansion/Contraction/Churn. The zero-fill is
critical — churn is a month with no subscription rows, so without the dense grid
there'd be no row to detect the drop.

**Q: Why a date spine? What problem does it solve?**
A: Subscriptions only have start/end dates, not a row per month. To get a monthly
snapshot I cross-join subscriptions against a generated series of months and keep
the months where the subscription is active. I used `dbt_utils.date_spine` so it's
warehouse-portable.

**Q: How would you optimize this on a billion-row table?**
A: Make `fct_arr_snapshot` an **incremental** model so I only process recent
months, partition/cluster by `month_start`, push filters down to staging, and
avoid the full cross join by bounding the date spine to each subscription's active
range. On Snowflake I'd cluster the fact by month and account.

**Q: Window function vs self-join for prior-month value?**
A: `LAG` is cleaner and far faster — a single ordered pass vs an O(n²)-ish
self-join on `month = month-1`. Self-joins also silently miss gaps; the windowed
approach over a dense grid handles them.

### dbt / data engineering

**Q: Explain your layering (staging/intermediate/marts).**
A: Staging is 1:1 cleaning with no business logic. Intermediate holds reusable
business logic (the ARR snapshot and change classification) as ephemeral CTEs.
Marts are the tested, documented star schema that BI consumes. The separation
makes each layer single-purpose and auditable.

**Q: Why ephemeral for intermediates?**
A: They're building blocks used only by the marts. Ephemeral compiles them inline
so there's no extra physical table to store, refresh, or get stale — but the logic
stays modular and readable.

**Q: How do you guarantee data quality?**
A: 59 dbt tests run on every build — `not_null`, `unique`, `relationships` for FK
integrity, `accepted_values` for enums, `accepted_range` for non-negative money.
Plus two singular tests that assert business invariants like waterfall
reconciliation. In production these gate every PR in CI.

**Q: How do you handle schema changes from Salesforce?**
A: Staging isolates the blast radius — only the staging model references raw
columns, so a rename is a one-line fix. `accepted_values`/`not_null` tests fail
loudly if an unexpected value or null appears, so drift is caught, not silent.

### Data modeling

**Q: Why star schema over normalized or one-big-table?**
A: BI engines (Power BI's VertiPaq, DAX) are built for star schemas — fast filter
propagation from dims to facts, simple mental model for analysts. Full 3NF would
mean many joins per query; OBT duplicates dimensions and kills reuse and slicing.

**Q: Natural keys vs surrogate keys — why surrogates?**
A: Surrogates (hashed via `generate_surrogate_key`) decouple the model from source
keys, keep joins uniform, and set me up for Type-2 SCDs later (where one natural
key needs multiple rows). I keep the natural key as an attribute for traceability.

**Q: What's the grain of your fact tables?**
A: `fct_arr_snapshot` is account × month; `fct_invoices` is one invoice line;
`fct_subscription_events` is one opportunity. Declaring grain up front prevents
fan-out/double-counting.

### Power BI / DAX

**Q: How do you compute NRR in DAX?**
A: `NRR = (Starting ARR + Expansion − Contraction − Churned) / Starting ARR`,
where Starting ARR is `SUM(prev_arr)`. I sum the pre-computed buckets from the
fact so DAX stays simple and matches the warehouse exactly.

**Q: Why single-direction relationships?**
A: Bidirectional filters create ambiguous filter paths in a multi-fact model and
hurt performance. Single-direction dim→fact is deterministic and fast; I model
many-to-many explicitly only when truly needed.

**Q: How do you make reports fast?**
A: Star schema, single-direction relationships, import mode, pre-aggregated
waterfall buckets so visuals just `SUM`, and `VAR` in measures to avoid recomputing
sub-expressions. I validate every key measure against a SQL query on the warehouse.

### Cloud warehouse / governance / security

**Q: How did you implement least privilege?**
A: Two Snowflake roles — `TRANSFORMER` owns and writes the database; `ANALYST` gets
`SELECT` on the `MARTS` schema only, never RAW or STAGING. `FUTURE GRANTS` means
new marts are readable automatically without re-granting.

**Q: How do you protect PII?**
A: A Snowflake masking policy redacts `account_name` for non-privileged roles, and
Power BI row-level security restricts users to their region. PII never reaches the
analyst-facing layer in the clear.

**Q: How would you migrate this to BigQuery?**
A: Swap the dbt adapter/profile; models already use `dbt_utils` macros
(`date_spine`, `generate_surrogate_key`) for portability. I'd review a few
dialect-specific functions (`strftime`, date arithmetic) and the RBAC, which becomes
IAM + authorized views on BigQuery.

### AI ways of working

**Q: The role is "AI-first." How did you use AI here, and how do you keep it safe?**
A: I used an LLM assistant to scaffold boilerplate (staging models, schema.yml,
DAX), draft tests, and generate documentation — then I validated everything: the
pipeline only ships because 75/75 dbt nodes pass and the waterfall reconciles. My
rule is AI accelerates the first draft; tests and reconciliation are the gate. The
companion PipelineCopilot project formalizes this with human-in-the-loop NL→SQL and
AI-proposed data-quality tests.

### Business partnership / behavioral

**Q: A stakeholder asks for "churn." What do you do?**
A: Clarify which churn — revenue (gross/net) or logo, and over what period and
segment. Those are very different numbers. I'd show the definition I'm using
(it's in the data dictionary) and confirm it matches their decision before
building, then expose it as a reusable measure so the next person doesn't re-ask.

**Q: How do you build trust with non-technical partners?**
A: Plain-language metric definitions, a single source of truth (the semantic
layer), and reconciliation they can verify. When I have to say "this number is
limited because X," I say it early rather than after they've made a decision.

---

## 8. Trade-offs & what I'd do next

- **Synthetic data** keeps it reproducible but can look idealized. I tuned churn
  (~1–2.5%/mo by segment) and NRR toward real SaaS benchmarks; with real data I'd
  validate distributions against finance's actuals.
- **Full-refresh marts** are fine at this scale; the first production change would
  be **incremental** snapshot models and clustering on Snowflake.
- **Next steps:** Fivetran/Airbyte ingestion to replace seeds, GitHub Actions CI
  running `dbt build` on every PR, a Type-2 SCD on `dim_account` for segment
  changes, and a cohort-retention model. Then the AI tooling in PipelineCopilot.

> **The one-liner to remember:** "I made revenue numbers *trustworthy* — the ARR
> waterfall reconciles to zero variance in SQL, enforced by a test that blocks the
> build, with governance and lineage so the business knows exactly where every
> number comes from."
