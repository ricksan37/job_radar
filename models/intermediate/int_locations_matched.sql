{# Finds the commune behind each location as written, or else its department or
   its region. The names are compared without their article: France Travail writes
   "78 - Pecq" for Le Pecq. #}

{% set without_article = "'^(le|la|les|l) '" %}

with listings_keyed as (

    select * from {{ ref('int_listings_keyed') }}

),

communes as (

    select * from {{ ref('stg_geo__communes') }}

),

locations as (

    select distinct
        location,
        regexp_replace(city_key, {{ without_article }}, '') as place_key,
        -- "75 - Paris", "Paris - 75" or "Paris (75)".
        coalesce(
            nullif(regexp_extract(location, '^(\d[\dAB]\d?) - ', 1), ''),
            nullif(regexp_extract(location, '( - |\()(\d[\dAB]\d?)\)?$', 2), '')
        ) as stated_department_code
    from listings_keyed
    where location is not null

),

communes_keyed as (

    select
        *,
        regexp_replace(
            {{ text_key('commune_name') }}, {{ without_article }}, ''
        ) as place_key
    from communes

),

{# Without a department, a name shared by several communes stays unknown. #}
unique_names as (

    select *
    from communes_keyed
    qualify count(*) over (partition by place_key) = 1

),

departments as (

    select distinct
        department_code,
        department_name,
        region_name
    from communes

),

regions as (

    select distinct
        region_name,
        regexp_replace(
            {{ text_key('region_name') }}, {{ without_article }}, ''
        ) as place_key
    from communes
    where region_name is not null

),

matched as (

    select
        locations.location,
        coalesce(in_department.commune_code, unique_names.commune_code)
            as commune_code,
        coalesce(in_department.commune_name, unique_names.commune_name)
            as city_name,
        coalesce(departments.department_code, unique_names.department_code)
            as department_code,
        coalesce(departments.department_name, unique_names.department_name)
            as department_name,
        coalesce(
            departments.region_name,
            unique_names.region_name,
            regions.region_name
        ) as region_name
    from locations
    left join communes_keyed as in_department
        on locations.stated_department_code = in_department.department_code
        and locations.place_key = in_department.place_key
    left join departments
        on locations.stated_department_code = departments.department_code
    left join unique_names
        on locations.stated_department_code is null
        and locations.place_key = unique_names.place_key
    left join regions
        on locations.stated_department_code is null
        and locations.place_key = regions.place_key

),

identified as (

    select
        location,
        -- The most precise level known gives the key.
        coalesce(
            commune_code,
            'department-' || department_code,
            'region-' || region_name
        ) as location_key,
        city_name,
        department_code,
        department_name,
        region_name
    from matched

)

select * from identified
