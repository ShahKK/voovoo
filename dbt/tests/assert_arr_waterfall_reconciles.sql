-- Blocking data-quality test: the ARR waterfall must reconcile every month.
--   ending_arr = starting_arr + new_arr + expansion_arr - contraction_arr - churned_arr
-- Starting ARR for a month is the sum of prior-month ARR across accounts, which
-- also equals the previous month's ending ARR. This test returns rows only when
-- a month fails to reconcile (tolerance 1 cent for floating point).

with monthly as (
    select
        month_start,
        sum(prev_arr)        as starting_arr,
        sum(new_arr)         as new_arr,
        sum(expansion_arr)   as expansion_arr,
        sum(contraction_arr) as contraction_arr,
        sum(churned_arr)     as churned_arr,
        sum(arr)             as ending_arr
    from {{ ref('fct_arr_snapshot') }}
    group by 1
)

select
    *,
    ending_arr - (starting_arr + new_arr + expansion_arr - contraction_arr - churned_arr) as variance
from monthly
where abs(ending_arr - (starting_arr + new_arr + expansion_arr - contraction_arr - churned_arr)) > 0.01
