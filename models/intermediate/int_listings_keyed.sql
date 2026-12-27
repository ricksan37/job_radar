{# Gives every listing the key that says which offer it is. The rule is strict
   on purpose: titles that are merely close stay apart, because a visible
   duplicate costs less than two jobs merged into one. #}

with listings as (

    select * from {{ ref('int_listings_unioned') }}

),

keyed as (

    select
        *,
        {{ text_key('company_name') }} as company_key,
        {{ title_key('job_title') }} as title_key,
        coalesce({{ city_key('location') }}, 'unknown') as city_key
    from listings

),

identified as (

    select
        -- Without a company name, nothing proves that two listings are the same
        -- offer: the listing keeps an offer of its own.
        md5(
            coalesce(company_key, listing_id) || '|' || title_key
            || '|' || city_key
        ) as offer_id,
        *
    from keyed

)

select * from identified