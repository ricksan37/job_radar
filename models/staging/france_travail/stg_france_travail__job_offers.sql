with source as (

    select * from {{ source('france_travail', 'job_offers') }}

),

{# File names end with the date and time of the pull, so the greatest name is
   the latest pull. Offers missing from it are no longer online. #}
latest_pull as (

    select resultats
    from source
    where filename = (select max(filename) from source)

),

unnested as (

    select unnest(resultats) as offer
    from latest_pull

),

renamed as (

    select
        offer.id as job_offer_id,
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

)

select * from renamed