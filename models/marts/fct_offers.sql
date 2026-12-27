with listings_keyed as (

    select * from {{ ref('int_listings_keyed') }}

),

locations_matched as (

    select * from {{ ref('int_locations_matched') }}

),

listings_located as (

    select
        listings_keyed.*,
        locations_matched.location_key
    from listings_keyed
    left join locations_matched
        on listings_keyed.location = locations_matched.location

),

offers as (

    select
        offer_id,
        -- Part of offer_id, so every listing of an offer has the same one.
        any_value(company_key) as company_key,

        -- The latest wording is kept: it is the one behind the link.
        arg_max(job_title, (listed_on, listing_id)) as job_title,
        arg_max(company_name, (listed_on, listing_id)) as company_name,
        arg_max(location, (listed_on, listing_id)) as location,
        arg_max(location_key, (listed_on, listing_id)) as location_key,

        -- arg_max skips nulls: a job board that is silent on the contract, the
        -- salary or the link does not erase what another one gave.
        arg_max(contract_type, (listed_on, listing_id)) as contract_type,
        arg_max(experience_years, (listed_on, listing_id)) as experience_years,
        arg_max(salary_text, (listed_on, listing_id)) as salary_text,
        arg_max(offer_url, (listed_on, listing_id)) as offer_url,

        list_sort(list(distinct job_board)) as job_boards,
        min(listed_on) as first_listed_on,
        max(listed_on) as last_listed_on,
        bool_or(has_full_text) as has_full_text

    from listings_located
    group by 1

),

flagged as (

    select
        *,

        -- Same rule as is_data_job in France Data Market, so that both
        -- projects call the same thing a data offer. A change there must be
        -- copied here.
        regexp_matches(
            lower(job_title),
            '\b(data|datas|donn[ée]es?|bi|business intelligence|d[ée]cisionnel(le)?|analytics|machine learning|ml|mlops|dataops|dataviz|datascientist|sql|statisticien(ne)?)\b'
        )
        and not regexp_matches(
            lower(job_title),
            '(data[ -]?centers?|protection des donn|data protection)'
        ) as is_data_job,

        -- True on evidence only: false means that nothing says the role is
        -- senior. "Manager" is left out, since "data manager" is a job, not a
        -- level.
        regexp_matches(
            lower(job_title),
            '\b(s[ée]niors?|confirm[ée]e?s?|exp[ée]riment[ée]e?s?|lead|principal|staff|head|experte?|directeur|directrice|director)\b'
        )
        or coalesce(experience_years >= 5, false) as is_senior_role

    from offers

)

select * from flagged