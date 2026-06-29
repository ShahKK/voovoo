# Charts & Screenshots

## Generated charts (from the warehouse)

These are produced automatically from the built DuckDB warehouse by
`python data-generator/make_charts.py` and are embedded in the root README:

- `arr_waterfall.png` trailing-12-month ARR bridge (reconciles to zero variance).
- `arr_trend.png` monthly ARR across the full history.

Regenerate them any time after `dbt build`.

## Optional Power BI captures

To round out the README with the BI layer, build the report per
[../../powerbi/README.md](../../powerbi/README.md) and drop in:

- `exec_dashboard.png` the executive page (ARR trend, NRR/GRR cards, churn).
- `explore_page.png` the self-serve explore page with slicers.
