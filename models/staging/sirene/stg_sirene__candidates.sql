with source as (

    select * from {{ source('sirene', 'sirene_search') }}

),

unnested as (

    select
        company_name as searched_name,
        unnest(candidates) as candidate
    from source

),

renamed as (

    select
        searched_name || '-' || candidate.siren as candidate_id,
        searched_name,
        candidate.siren,
        trim(candidate.nom_raison_sociale) as legal_name,
        candidate.etat_administratif = 'A' as is_active,
        candidate.categorie_entreprise as company_category,
        candidate.tranche_effectif_salarie as headcount_code,
        -- SIRENE writes 1900-01-01 when it does not know the date.
        nullif(cast(candidate.date_creation as date), date '1900-01-01')
            as registered_on

    from unnested

)

select * from renamed