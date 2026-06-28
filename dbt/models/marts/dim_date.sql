-- Calendar dimension covering the full analysis window.
-- Range is fixed wide enough to contain all generated data (2022 + 36 months).

with days as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2021-01-01' as date)",
        end_date="cast('2026-01-01' as date)"
    ) }}
)

select
    cast(date_day as date)                              as date_day,
    cast(date_trunc('month', date_day) as date)         as month_start,
    extract(year from date_day)                         as calendar_year,
    extract(quarter from date_day)                      as calendar_quarter,
    extract(month from date_day)                        as calendar_month,
    extract(day from date_day)                          as day_of_month,
    strftime(date_day, '%B')                            as month_name,
    'Q' || extract(quarter from date_day) || ' ' || extract(year from date_day) as quarter_label,
    date_day = (date_trunc('month', date_day) + interval '1 month' - interval '1 day') as is_month_end
from days
