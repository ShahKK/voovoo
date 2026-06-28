with source as (
    select * from {{ ref('raw_subscriptions') }}
)

select
    cast(subscription_id as varchar)            as subscription_id,
    cast(account_id as varchar)                 as account_id,
    cast(product_id as varchar)                 as product_id,
    cast(mrr as double)                         as mrr,
    try_cast(start_date as date)                as start_date,
    try_cast(nullif(cast(end_date as varchar), '') as date) as end_date,
    cast(status as varchar)                     as status
from source
