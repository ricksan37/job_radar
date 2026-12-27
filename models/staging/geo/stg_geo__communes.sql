with source as (

    select * from {{ source('geo', 'communes') }}

),

{# Folder names are dates, so the greatest path is the latest collection. #}
latest_collection as (

    select *
    from source
    where filename = (select max(filename) from source)

),

renamed as (

    select
        code as commune_code,
        nom as commune_name,
        departement.code as department_code,
        departement.nom as department_name,
        region.nom as region_name

    from latest_collection

)

select * from renamed
