# Voovoo — Data Dictionary

Metric definitions and the published marts schema. Lineage for every column is
browsable via `dbt docs serve` (run from `dbt/`).

## Metric definitions

| Metric | Definition |
|---|---|
| MRR | Monthly recurring revenue summed across an account's active subscriptions. |
| ARR | MRR × 12. |
| Starting ARR | Sum of prior-month ARR across accounts; equals the prior month's Ending ARR. |
| New ARR | ARR from accounts with no prior-month ARR (first-ever or reactivated). |
| Expansion ARR | Positive ARR change from accounts already active the prior month. |
| Contraction ARR | Negative ARR change from accounts still active (absolute value). |
| Churned ARR | ARR lost from accounts dropping to $0 (absolute value). |
| Net New ARR | New + Expansion − Contraction − Churned. |
| GRR | (Starting − Contraction − Churned) / Starting. |
| NRR | (Starting + Expansion − Contraction − Churned) / Starting. |
| Logo Churn Rate | Distinct churned accounts / active accounts. |

**Reconciliation guarantee:** `Ending ARR = Starting ARR + New + Expansion − Contraction − Churned`, enforced by the dbt test `assert_arr_waterfall_reconciles`.

## fct_arr_snapshot — grain: account × month

| Column | Type | Description |
|---|---|---|
| arr_snapshot_sk | varchar | Surrogate PK (account_id + month_start). |
| account_sk | varchar | FK → dim_account. |
| account_id | varchar | Natural account key. |
| month_start | date | First day of the snapshot month (FK → dim_date). |
| mrr | double | Account MRR in the month. |
| arr | double | mrr × 12. |
| prev_arr | double | Prior month's ARR (Starting ARR component). |
| arr_change | double | arr − prev_arr. |
| change_category | varchar | New / Reactivation / Expansion / Contraction / Churn / No Change. |
| new_arr | double | Waterfall bucket: New + Reactivation. |
| expansion_arr | double | Waterfall bucket: expansion (positive). |
| contraction_arr | double | Waterfall bucket: contraction (positive magnitude). |
| churned_arr | double | Waterfall bucket: churn (positive magnitude). |
| is_active_account | int | 1 if mrr > 0 that month, else 0. |

## dim_account — grain: account

| Column | Type | Description |
|---|---|---|
| account_sk | varchar | Surrogate PK. |
| account_id | varchar | Natural key. |
| account_name | varchar | Account name (PII — masked from ANALYST role in Snowflake). |
| industry | varchar | Account industry. |
| segment | varchar | SMB / Mid-Market / Enterprise. |
| region | varchar | NA / EMEA / APAC / LATAM (RLS boundary). |
| created_date | date | Account creation date. |

## dim_product — grain: product

| Column | Type | Description |
|---|---|---|
| product_sk | varchar | Surrogate PK. |
| product_id | varchar | Natural key. |
| product_name | varchar | Product name. |
| product_family | varchar | Platform / Analytics / Reporting / Integration / Services. |
| list_price | double | Monthly list price. |

## dim_date — grain: day

| Column | Type | Description |
|---|---|---|
| date_day | date | The day (PK). |
| month_start | date | First day of the month. |
| calendar_year / calendar_quarter / calendar_month | int | Calendar parts. |
| month_name | varchar | Full month name. |
| quarter_label | varchar | e.g. "Q3 2024". |
| is_month_end | boolean | True on the last day of the month. |

## fct_subscription_events — grain: opportunity

| Column | Type | Description |
|---|---|---|
| event_sk | varchar | Surrogate PK. |
| account_sk | varchar | FK → dim_account. |
| event_type | varchar | New Business / Renewal / Upsell / Downsell / Churn. |
| stage | varchar | Opportunity stage. |
| amount | double | Annualized deal amount (negative for downsell). |
| event_date | date | Close date (FK → dim_date). |

## fct_invoices — grain: invoice line

| Column | Type | Description |
|---|---|---|
| invoice_sk | varchar | Surrogate PK. |
| account_sk | varchar | FK → dim_account. |
| subscription_sk | varchar | FK to the subscription. |
| amount | double | Invoice amount. |
| invoice_date | date | Invoice date (FK → dim_date). |
| paid_date | date | Payment date (null if unpaid). |
| is_paid | boolean | Whether the invoice has been paid. |
