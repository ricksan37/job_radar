{% set salary_pattern %}(Annuel|Mensuel|Horaire) de (\d+(?:\.\d+)?) Euros(?: à (\d+(?:\.\d+)?) Euros)?{% endset %}

with job_offer_pulls as (

    select * from {{ ref('stg_france_travail__job_offer_pulls') }}

),

salary_read as (

    select
        *,
        -- regexp_extract gives '' when nothing matches.
        nullif(regexp_extract(salary_text, '{{ salary_pattern }}', 1), '') as period_text,
        cast(nullif(regexp_extract(salary_text, '{{ salary_pattern }}', 2), '') as double) as amount_1,
        cast(nullif(regexp_extract(salary_text, '{{ salary_pattern }}', 3), '') as double) as amount_2
    from job_offer_pulls

),

prepared as (

    select
        job_offer_id,
        pulled_at,
        job_title,
        location,
        contract_type as contract_code,
        experience_text,
        salary_text,
        case period_text
            when 'Annuel' then 'annual'
            when 'Mensuel' then 'monthly'
            when 'Horaire' then 'hourly'
        end as salary_period,
        amount_1 as salary_min,
        coalesce(amount_2, amount_1) as salary_max,

        -- The name can be filled in or corrected later, for the same job: the
        -- last known one goes on every version. arg_max skips nulls.
        arg_max(company_name, pulled_at) over (partition by job_offer_id) as company_name,
        max(pulled_at) over (partition by job_offer_id) as last_seen_at

    from salary_read

),

compared as (

    select
        *,
        -- Cleaned values only: another wording of the same salary, title or
        -- city is not a change.
        row(
            {{ title_key('job_title') }},
            {{ city_key('location') }},
            contract_code,
            experience_text,
            salary_period,
            salary_min,
            salary_max
        ) as tracked_values
    from prepared

),

flagged as (

    select
        *,
        -- The previous row is the previous pull that shows the offer, however
        -- old: an offer that leaves and comes back unchanged keeps its version.
        -- "is distinct from" makes the first pull a new version, and two nulls
        -- equal.
        tracked_values is distinct from lag(tracked_values) over (
            partition by job_offer_id
            order by pulled_at
        ) as is_new_version
    from compared

),

numbered as (

    select
        *,
        sum(cast(is_new_version as integer)) over (
            partition by job_offer_id
            order by pulled_at
        ) as version_number
    from flagged

),

{# One row per version, with its latest wording. #}
versions as (

    select
        *,
        min(pulled_at) over (partition by job_offer_id, version_number) as valid_from
    from numbered
    qualify pulled_at = max(pulled_at) over (partition by job_offer_id, version_number)

),

bounded as (

    select
        *,
        lead(valid_from) over (
            partition by job_offer_id
            order by version_number
        ) as valid_to
    from versions

),

final as (

    select
        job_offer_id || '|' || version_number as job_offer_version_id,
        job_offer_id,
        cast(version_number as integer) as version_number,
        job_title,
        company_name,
        location,
        contract_code,
        experience_text,
        salary_text,
        salary_period,
        salary_min,
        salary_max,
        valid_from,
        valid_to,
        valid_to is null as is_latest_version,
        last_seen_at
    from bounded

)

select * from final
