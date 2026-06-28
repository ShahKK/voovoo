with source as (
    select * from {{ ref('raw_products') }}
)

select
    cast(product_id as varchar)      as product_id,
    cast(product_name as varchar)    as product_name,
    cast(product_family as varchar)  as product_family,
    cast(list_price as double)       as list_price
from source
