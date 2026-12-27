{# Chooses the SIRENE company behind each employer name. The rule prefers no
   answer to a wrong one: many small companies share the name of a known one. #}

with candidates as (

    select * from {{ ref('stg_sirene__candidates') }}

),

same_name as (

    select distinct
        {{ text_key('searched_name') }} as company_key,
        siren,
        company_category,
        registered_on,
        coalesce(headcount_code, 'NN') <> 'NN'
        or coalesce(company_category in ('ETI', 'GE'), false) as is_size_known,
        -- Codes from 12 up: at least 20 employees.
        coalesce(
            headcount_code in (
                '12', '21', '22', '31', '32', '41', '42', '51', '52', '53'
            ),
            false
        )
        or coalesce(company_category in ('ETI', 'GE'), false) as is_sizeable
    from candidates
    where is_active
        and {{ text_key('legal_name') }} = {{ text_key('searched_name') }}

),

counted as (

    select
        *,
        count(*) over (partition by company_key) as same_name_count,
        count(*) filter (where is_sizeable)
            over (partition by company_key) as sizeable_count
    from same_name

),

matched as (

    select
        company_key,
        company_category,
        registered_on
    from counted
    where (same_name_count = 1 and is_size_known)
        or (sizeable_count = 1 and is_sizeable)

)

select * from matched