# Power BI — Build Guide

The `.pbix` is a binary file, so this folder ships the **model design, DAX, and a
step-by-step build guide** instead. Following it reproduces the report in ~30 min.

## 1. Connect to data

**Option A — DuckDB (local dev):** Install the [DuckDB ODBC driver], create a
System DSN pointing at `voovoo.duckdb`, then *Get Data → ODBC*. Import these
tables from the `main_marts` schema:
`fct_arr_snapshot`, `fct_invoices`, `fct_subscription_events`, `dim_account`,
`dim_product`, `dim_date`.

**Option B — Snowflake (cloud):** *Get Data → Snowflake*, point at the
`ANALYTICS.MARTS` schema, **Import** mode (the dataset is small). Use the
`ANALYST` role created in [../governance/snowflake_rbac.sql](../governance/snowflake_rbac.sql).

## 2. Build the model (star schema)

Create these single-direction relationships (one-to-many, filter from dim → fact):

| From (1) | To (*) | Notes |
|---|---|---|
| `dim_date[month_start]` | `fct_arr_snapshot[month_start]` | active |
| `dim_account[account_sk]` | `fct_arr_snapshot[account_sk]` | active |
| `dim_date[date_day]` | `fct_invoices[invoice_date]` | active |
| `dim_account[account_sk]` | `fct_invoices[account_sk]` | active |
| `dim_account[account_sk]` | `fct_subscription_events[account_sk]` | active |
| `dim_date[date_day]` | `fct_subscription_events[event_date]` | active |

- Mark **`dim_date`** as a Date table (using `date_day`).
- Keep all relationships **single-direction** — no bidirectional filters (perf + avoids ambiguity).
- Hide raw key columns and all fact columns that are summed via measures.

## 3. Add measures

Create a `_Measures` table (Enter Data → empty table) and paste everything from
[measures.dax](measures.dax).

## 4. Pages

### Executive
- **Cards:** `[ARR (End of Period)]`, `[Net Revenue Retention]`, `[Gross Revenue Retention]`, `[Logo Churn Rate]`.
- **Line chart:** `[ARR (End of Period)]` by `dim_date[month_start]`.
- **Waterfall chart:** Category = a disconnected bucket table (New / Expansion / Contraction / Churned), Values = the matching measures; or use the built-in waterfall with `[Net New ARR]` broken down by `fct_arr_snapshot[change_category]`.
- **Bar:** `[ARR (End of Period)]` by `dim_account[segment]`.

### Self-Serve Explore
- Slicers: `segment`, `region`, `dim_product[product_family]`, `month_start`.
- Matrix: `[ARR]`, `[Net New ARR]`, `[NRR]` by `region` × `segment`.

## 5. Performance & validation
- Measures use `VAR` to avoid recomputing sub-expressions.
- Validate `[ARR (End of Period)]` against the warehouse:
  `select sum(arr) from main_marts.fct_arr_snapshot where month_start = (select max(month_start) from main_marts.fct_arr_snapshot);`
  The Power BI card must match exactly.

## 6. Row-Level Security
Implement the region-based RLS role described in
[../governance/powerbi_rls.md](../governance/powerbi_rls.md).

[DuckDB ODBC driver]: https://duckdb.org/docs/api/odbc/overview
