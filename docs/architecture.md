# Voovoo — Architecture

```mermaid
flowchart LR
    GEN["Data Generator<br/>(Python / Faker)"] -->|CSV seeds| RAW

    subgraph WH["Cloud Data Warehouse — DuckDB (dev) / Snowflake (prod)"]
        RAW["RAW<br/>raw_accounts, raw_products,<br/>raw_subscriptions,<br/>raw_opportunities, raw_invoices"]
        STG["STAGING (views)<br/>stg_salesforce__*"]
        INT["INTERMEDIATE (ephemeral)<br/>int_subscription_monthly<br/>int_arr_changes"]
        MARTS["MARTS (tables)<br/>dim_account, dim_product, dim_date<br/>fct_arr_snapshot,<br/>fct_subscription_events, fct_invoices"]
        RAW --> STG --> INT --> MARTS
    end

    MARTS -->|import| PBI["Power BI<br/>Exec + Self-Serve pages<br/>DAX measures, RLS"]

    DBT["dbt Core<br/>59 tests · docs · lineage"] -.orchestrates.-> STG
    DBT -.orchestrates.-> INT
    DBT -.orchestrates.-> MARTS
```

## Layer responsibilities

| Layer | Materialization | Purpose |
|---|---|---|
| RAW (seeds) | table | Landed source data. In prod, loaded by Fivetran/Airbyte. |
| STAGING | view | 1:1 cleaning, typing, enum standardization. No business logic. |
| INTERMEDIATE | ephemeral | ARR snapshot spine + month-over-month change classification (window functions). |
| MARTS | table | Star schema consumed by BI; surrogate keys, tested, documented. |

## Why these choices
- **DuckDB for dev, Snowflake for prod:** the project runs end-to-end locally for
  free (anyone can reproduce it), while the Snowflake target + RBAC scripts show
  the real cloud-deployment path. Models use `dbt_utils` macros for portability.
- **Ephemeral intermediates:** the ARR logic is composed into the marts at build
  time — no extra physical tables to manage.
- **Pre-computed waterfall buckets** in `fct_arr_snapshot` make the BI layer
  trivial and guarantee reconciliation in SQL rather than in DAX.
