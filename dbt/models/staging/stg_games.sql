-- Latest store metadata per game.
with latest as (

    select
        record:app_id::int                   as app_id,
        record:payload:data                  as data,
        record:extracted_at::timestamp_ntz   as extracted_at
    from {{ source('raw', 'app_details') }}
    qualify row_number() over (partition by app_id order by extracted_at desc) = 1

)

select
    app_id,
    data:name::string                                       as game_name,
    data:type::string                                       as app_type,
    data:is_free::boolean                                   as is_free,
    -- prices arrive in cents; free games have no price_overview
    iff(is_free, 0, data:price_overview:final::int / 100)::number(10, 2)   as price_usd,
    iff(is_free, 0, data:price_overview:initial::int / 100)::number(10, 2) as list_price_usd,
    coalesce(data:price_overview:discount_percent::int, 0)  as discount_pct,
    data:genres                                             as genres,
    try_to_date(data:release_date:date::string, 'MON DD, YYYY') as release_date,
    data:developers[0]::string                              as developer,
    data:publishers[0]::string                              as publisher,
    data:metacritic:score::int                              as metacritic_score,
    data:header_image::string                               as header_image_url,
    extracted_at
from latest
