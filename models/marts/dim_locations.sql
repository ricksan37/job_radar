with locations_matched as (

    select * from {{ ref('int_locations_matched') }}

),

places as (

    select distinct
        location_key,
        city_name,
        department_code,
        department_name,
        region_name
    from locations_matched
    where location_key is not null

)

select * from places
