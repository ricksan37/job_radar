with source as (

    select * from {{ source('alert_emails', 'email_offers') }}

),

renamed as (

    select
        message_id || '-' || position as shown_offer_id,
        job_board,
        cast(received_at as date) as shown_on,

        trim(title) as job_title,
        trim(company) as company_name,
        trim(location) as location,
        -- Cast because a column that is null in every line is read as JSON.
        cast(contract as varchar) as contract_type,
        -- Indeed writes thousands with a narrow no-break space.
        replace(cast(salary as varchar), chr(8239), ' ') as salary_text,
        cast(excerpt as varchar) as excerpt,
        cast(url as varchar) as offer_url

    from source

)

select * from renamed
