with source as (
    select * from {{ ref('raw_invoices') }}
)

select
    cast(invoice_id as varchar)         as invoice_id,
    cast(account_id as varchar)         as account_id,
    cast(subscription_id as varchar)    as subscription_id,
    cast(amount as double)              as amount,
    try_cast(invoice_date as date)      as invoice_date,
    try_cast(nullif(cast(paid_date as varchar), '') as date) as paid_date,
    case when nullif(cast(paid_date as varchar), '') is null
         then false else true end       as is_paid
from source
