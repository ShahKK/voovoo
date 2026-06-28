-- Explode each subscription into one row per active month.
-- A subscription is active in a month when it started on/before the month and
-- has not yet ended (end_date is null or strictly after the month start).

with subscriptions as (
    select * from {{ ref('stg_salesforce__subscriptions') }}
),

bounds as (
    select
        date_trunc('month', min(start_date)) as min_month,
        date_trunc('month', max(coalesce(end_date, start_date))) as max_month
    from subscriptions
),

months as (
    select distinct d.month_start
    from {{ ref('dim_date') }} d
    cross join bounds b
    where d.date_day = d.month_start
      and d.month_start >= b.min_month
      and d.month_start <= b.max_month
)

select
    s.account_id,
    s.subscription_id,
    s.product_id,
    m.month_start,
    s.mrr
from months m
join subscriptions s
    on s.start_date <= m.month_start
   and (s.end_date is null or s.end_date > m.month_start)
