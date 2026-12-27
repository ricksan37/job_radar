with listings_keyed as (

    select * from {{ ref('int_listings_keyed') }}

),

tools as (

    select * from {{ ref('tools') }}

),

offer_texts as (

    select
        offer_id,
        lower(string_agg(concat_ws(' ', job_title, listing_text), ' '))
            as offer_text
    from listings_keyed
    group by 1

),

matched as (

    select
        offer_texts.offer_id || '-' || tools.tool as offer_tool_id,
        offer_texts.offer_id,
        tools.tool
    from offer_texts
    inner join tools
        on regexp_matches(
            replace(
                offer_texts.offer_text, coalesce(tools.false_friend, ''), ''
            ),
            tools.pattern
        )

)

select * from matched
