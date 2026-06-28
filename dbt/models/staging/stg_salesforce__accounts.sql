with source as (
    select * from {{ ref('raw_accounts') }}
)

select
    cast(account_id as varchar)        as account_id,
    cast(name as varchar)              as account_name,
    cast(industry as varchar)          as industry,
    cast(segment as varchar)           as segment,
    cast(region as varchar)            as region,
    try_cast(created_date as date)     as created_date
from source
