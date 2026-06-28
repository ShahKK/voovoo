with accounts as (
    select * from {{ ref('stg_salesforce__accounts') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['account_id']) }} as account_sk,
    account_id,
    account_name,
    industry,
    segment,
    region,
    created_date
from accounts
