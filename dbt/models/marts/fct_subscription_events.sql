-- Subscription change events. Grain: one row per sales opportunity, which marks
-- a New Business / Renewal / Upsell / Downsell / Churn event on an account.

with opportunities as (
    select * from {{ ref('stg_salesforce__opportunities') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['opp_id']) }}    as event_sk,
    {{ dbt_utils.generate_surrogate_key(['account_id']) }} as account_sk,
    opp_id,
    account_id,
    opportunity_type as event_type,
    stage,
    amount,
    close_date as event_date
from opportunities
