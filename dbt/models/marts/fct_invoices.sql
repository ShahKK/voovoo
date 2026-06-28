-- Invoice fact. Grain: one row per invoice line (one per active subscription-month).

with invoices as (
    select * from {{ ref('stg_salesforce__invoices') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['invoice_id']) }}      as invoice_sk,
    {{ dbt_utils.generate_surrogate_key(['account_id']) }}      as account_sk,
    {{ dbt_utils.generate_surrogate_key(['subscription_id']) }} as subscription_sk,
    invoice_id,
    account_id,
    subscription_id,
    amount,
    invoice_date,
    paid_date,
    is_paid
from invoices
