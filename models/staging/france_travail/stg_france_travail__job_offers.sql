with job_offer_pulls as (

    select * from {{ ref('stg_france_travail__job_offer_pulls') }}

),

{# Offers missing from the latest pull are no longer online. #}
latest_pull as (

    select * exclude (job_offer_pull_id, pulled_at)
    from job_offer_pulls
    where pulled_at = (select max(pulled_at) from job_offer_pulls)

)

select * from latest_pull
