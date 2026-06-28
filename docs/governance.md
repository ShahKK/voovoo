# Voovoo — Data Governance

How Voovoo handles security, lineage, quality, and documentation — the
practices an Enterprise Data team is expected to own.

## Access control (RBAC)
- Two least-privilege Snowflake roles: `TRANSFORMER` (dbt, read/write) and
  `ANALYST` (read-only on `MARTS` only). Source/staging schemas are never exposed
  to analysts. See [../governance/snowflake_rbac.sql](../governance/snowflake_rbac.sql).
- `FUTURE GRANTS` ensure new mart tables inherit read access automatically.

## Data security
- A Snowflake **masking policy** redacts `account_name` (PII) for the `ANALYST`
  role while leaving it intact for the transform service role.
- **Row-Level Security** in Power BI restricts users to their region; see
  [../governance/powerbi_rls.md](../governance/powerbi_rls.md).

## Lineage
- `dbt docs generate` produces a full column-level lineage graph (seed → staging
  → intermediate → marts). Browse with `dbt docs serve` from `dbt/`.

## Data quality
- 59 automated dbt tests run on every build: `not_null`, `unique`,
  `relationships` (FK integrity), `accepted_values` (enums), and
  `accepted_range` (no negative MRR/ARR).
- Two **singular** tests enforce business invariants:
  - `assert_arr_waterfall_reconciles` — the monthly ARR waterfall ties out to zero variance.
  - `assert_snapshot_starting_equals_prior_ending` — each month's Starting ARR equals the prior month's Ending ARR.
- In production these run in CI on every PR (see the GitHub Actions stretch goal),
  gating merges on green data quality.

## Documentation & naming
- Every model and key column carries a description in `schema.yml`.
- Naming conventions: `stg_<source>__<entity>`, `int_<concept>`,
  `dim_<entity>`, `fct_<grain>`; surrogate keys `<entity>_sk`; booleans `is_<x>`.
