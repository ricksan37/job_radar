{# Calendar of the semantic layer (its time spine), one row per day. The bounds
   follow the offers, so no end date has to be extended by hand. #}

with bounds as (

    select
        min(listed_on) as first_day,
        max(listed_on) as last_day
    from {{ ref('int_listings_keyed') }}

)

select
    cast(
        unnest(generate_series(first_day, last_day, interval 1 day)) as date
    ) as day
from bounds
