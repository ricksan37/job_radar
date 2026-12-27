with source as (

    select * from {{ source('startup_atlas', 'companies') }}

),

unnested as (

    select
        columns as column_names,
        unnest(rows) as company_values
    from source

),

{# Values are read by column name: their position changes when Startup Atlas
   adds a column. #}
named as (

    select map(column_names, company_values) as company
    from unnested

),

renamed as (

    select
        company['company_id'] ->> '$' as company_id,
        trim(company['company_name'] ->> '$') as company_name,
        cast(company['founded_year'] ->> '$' as integer) as founded_year,
        cast(company['last_round_date'] ->> '$' as date) as last_funded_on

    from named

)

select * from renamed