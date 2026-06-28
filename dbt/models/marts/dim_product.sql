with products as (
    select * from {{ ref('stg_salesforce__products') }}
)

select
    {{ dbt_utils.generate_surrogate_key(['product_id']) }} as product_sk,
    product_id,
    product_name,
    product_family,
    list_price
from products
