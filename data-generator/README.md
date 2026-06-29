# Data Generator

Generates Salesforce-style SaaS CRM + billing data with realistic ARR dynamics
and writes five CSV seeds into `../dbt/seeds/`.

## Run

```bash
python generate.py --accounts 200 --start 2022-01 --months 36 --seed 42
```

| Flag | Default | Meaning |
|---|---|---|
| `--accounts` | 200 | Number of accounts |
| `--start` | 2022-01 | First month (YYYY-MM) |
| `--months` | 36 | Months of history |
| `--seed` | 42 | RNG seed (reproducible output) |
| `--out` | `../dbt/seeds` | Output directory |

Faker is optional — without it, company names use a built-in fallback so the
script runs on the standard library alone.

## Output (default settings)

| Seed | Rows |
|---|---|
| raw_accounts | 200 |
| raw_products | 5 |
| raw_subscriptions | 353 |
| raw_opportunities | 615 |
| raw_invoices | 4,631 |

## Design notes
- All subscription start/end dates fall on month boundaries so monthly ARR
  reconciles cleanly.
- Each account starts with a Core Platform subscription (New Business), then rolls
  monthly for expansion (add-on), contraction (drop add-on), and churn, with
  segment-specific churn rates (SMB churns more than Enterprise).
- Annual renewal opportunities are emitted on each anniversary.
- One invoice per active subscription-month; the final month is left unpaid to
  simulate accounts receivable.
- Referential integrity is guaranteed (verified: zero orphan foreign keys).

## Charts

After `dbt build`, generate the README ARR visuals from the warehouse:

```bash
python make_charts.py
```

Writes `arr_waterfall.png` and `arr_trend.png` into `../docs/screenshots/`.

