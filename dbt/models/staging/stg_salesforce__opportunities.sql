with source as (
    select * from {{ ref('raw_opportunities') }}
)

select
    cast(opp_id as varchar)         as opp_id,
    cast(account_id as varchar)     as account_id,
    cast(stage as varchar)          as stage,
    cast(amount as double)          as amount,
    try_cast(close_date as date)    as close_date,
    cast(type as varchar)           as opportunity_type
from source
