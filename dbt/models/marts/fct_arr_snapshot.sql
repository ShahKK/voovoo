-- Monthly ARR snapshot. Grain: one row per account per month (from signup
-- through the end of data). Waterfall components are pre-computed per row from
-- mrr_change so they reconcile by construction:
--     arr_change = new_arr + expansion_arr - contraction_arr - churned_arr
-- and therefore  ending_arr = starting_arr + new + expansion - contraction - churn.

with changes as (
    select * from {{ ref('int_arr_changes') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['account_id', 'month_start']) }} as arr_snapshot_sk,
    {{ dbt_utils.generate_surrogate_key(['account_id']) }}               as account_sk,
    account_id,
    month_start,
    mrr,
    mrr * 12        as arr,
    prev_mrr * 12   as prev_arr,
    mrr_change * 12 as arr_change,
    change_category,

    -- Waterfall buckets (all expressed as positive ARR magnitudes).
    case when change_category in ('New', 'Reactivation') then mrr_change * 12 else 0 end as new_arr,
    case when change_category = 'Expansion'   then mrr_change * 12  else 0 end as expansion_arr,
    case when change_category = 'Contraction' then -mrr_change * 12 else 0 end as contraction_arr,
    case when change_category = 'Churn'       then -mrr_change * 12 else 0 end as churned_arr,

    case when mrr > 0 then 1 else 0 end as is_active_account
from changes
