-- The total starting ARR of each month must equal the prior month's ending ARR.
-- Returns rows only when a month-to-month handoff fails to tie out.

with monthly as (
    select
        month_start,
        sum(prev_arr) as starting_arr,
        sum(arr)      as ending_arr
    from {{ ref('fct_arr_snapshot') }}
    group by 1
),

with_prior as (
    select
        month_start,
        starting_arr,
        lag(ending_arr) over (order by month_start) as prior_ending_arr
    from monthly
)

select *
from with_prior
where prior_ending_arr is not null
  and abs(starting_arr - prior_ending_arr) > 0.01
