with source as (

    select * from {{ source('france_travail', 'job_offers') }}

),

unnested as (

    select
        {# File names end with the date and time of the pull. #}
        strptime(
            regexp_extract(filename, '(\d{4}-\d{2}-\d{2}_\d{4})\.json$', 1),
            '%Y-%m-%d_%H%M'
        ) as pulled_at,
        unnest(resultats) as offer
    from source

),

renamed as (

    select
        offer.id || '|' || strftime(pulled_at, '%Y-%m-%d %H:%M') as job_offer_pull_id,
        offer.id as job_offer_id,
        pulled_at,
        cast(offer.dateCreation as date) as published_on,
        trim(offer.intitule) as job_title,
        trim(offer.entreprise.nom) as company_name,
        trim(offer.lieuTravail.libelle) as location,
        offer.typeContrat as contract_type,
        trim(offer.experienceLibelle) as experience_text,
        trim(offer.salaire.libelle) as salary_text,
        offer.origineOffre.urlOrigine as offer_url,
        offer.description as job_description

    from unnested

),

{# An offer that matches several searches of the same pull comes once per
   search, with the same content. #}
deduplicated as (

    select distinct * from renamed

)

select * from deduplicated
