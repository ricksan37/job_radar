with listings_keyed as (

    select * from {{ ref('int_listings_keyed') }}

),

startup_atlas_companies as (

    select * from {{ ref('stg_startup_atlas__companies') }}

),

employers_sirene_matched as (

    select * from {{ ref('int_employers_sirene_matched') }}

),

employers as (

    select
        company_key,
        -- The latest wording is kept, as in fct_offers.
        arg_max(company_name, (listed_on, listing_id)) as company_name
    from listings_keyed
    where company_key is not null
    group by 1

),

startup_atlas_keyed as (

    select
        {{ text_key('company_name') }} as company_key,
        founded_year,
        last_funded_on
    from startup_atlas_companies

),

joined as (

    select
        employers.company_key,
        employers.company_name,
        employers_sirene_matched.company_category,
        -- Startup Atlas comes first: it has already compared its own year with
        -- the one of SIRENE.
        coalesce(
            startup_atlas_keyed.founded_year,
            year(employers_sirene_matched.registered_on)
        ) as founded_year,
        startup_atlas_keyed.last_funded_on
    from employers
    left join startup_atlas_keyed
        on employers.company_key = startup_atlas_keyed.company_key
    left join employers_sirene_matched
        on employers.company_key = employers_sirene_matched.company_key

)

select * from joined