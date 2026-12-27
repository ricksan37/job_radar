{# Puts both sources in one list with the same columns. Nothing is merged here:
   an offer found in both keeps one row per source. #}

with shown_offers as (

    select * from {{ ref('stg_alert_emails__shown_offers') }}

),

job_offers as (

    select * from {{ ref('stg_france_travail__job_offers') }}

),

from_alert_emails as (

    select
        shown_offer_id as listing_id,
        job_board,
        shown_on as listed_on,
        job_title,
        company_name,
        location,
        contract_type,
        cast(null as integer) as experience_years,
        salary_text,
        offer_url,
        excerpt as listing_text,
        false as has_full_text
    from shown_offers

),

from_france_travail as (

    select
        job_offer_id as listing_id,
        'france_travail' as job_board,
        published_on as listed_on,
        job_title,
        company_name,
        location,
        -- Same words as the emails for the codes that differ.
        case contract_type
            when 'MIS' then 'Intérim'
            when 'LIB' then 'Freelance'
            else contract_type
        end as contract_type,
        -- Only a stated duration is kept: "Débutant accepté" is not reliable.
        case
            when experience_text like '% An(s)%'
                then cast(split_part(experience_text, ' ', 1) as integer)
            when experience_text like '% Mois%'
                then cast(split_part(experience_text, ' ', 1) as integer) // 12
        end as experience_years,
        salary_text,
        offer_url,
        job_description as listing_text,
        true as has_full_text
    from job_offers

),

unioned as (

    select * from from_alert_emails
    union all
    select * from from_france_travail

)

select * from unioned