-- Account-level monthly MRR with month-over-month change classification.
--
-- Builds a dense account x month grid from each account's first active month
-- through the global last month, so a drop to zero MRR is detectable as churn.
-- LAG() supplies the prior month's MRR for classification.

with monthly as (
    select
        account_id,
        month_start,
        sum(mrr) as mrr
    from {{ ref('int_subscription_monthly') }}
    group by 1, 2
),

account_first as (
    select account_id, min(month_start) as first_month
    from monthly
    group by 1
),

all_months as (
    select distinct month_start from monthly
),

-- Every month from an account's signup through the global end of data.
grid as (
    select
        af.account_id,
        m.month_start
    from account_first af
    join all_months m
        on m.month_start >= af.first_month
),

joined as (
    select
        g.account_id,
        g.month_start,
        coalesce(mo.mrr, 0) as mrr
    from grid g
    left join monthly mo
        on mo.account_id = g.account_id
       and mo.month_start = g.month_start
),

with_lag as (
    select
        account_id,
        month_start,
        mrr,
        coalesce(lag(mrr) over (partition by account_id order by month_start), 0) as prev_mrr,
        coalesce(
            max(mrr) over (
                partition by account_id order by month_start
                rows between unbounded preceding and 1 preceding
            ), 0
        ) as max_prior_mrr
    from joined
)

select
    account_id,
    month_start,
    mrr,
    prev_mrr,
    mrr - prev_mrr as mrr_change,
    case
        when prev_mrr = 0 and mrr > 0 and max_prior_mrr > 0 then 'Reactivation'
        when prev_mrr = 0 and mrr > 0                       then 'New'
        when prev_mrr > 0 and mrr > prev_mrr                then 'Expansion'
        when prev_mrr > 0 and mrr < prev_mrr and mrr > 0    then 'Contraction'
        when prev_mrr > 0 and mrr = 0                       then 'Churn'
        else 'No Change'
    end as change_category
from with_lag
