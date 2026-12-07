-- Weekly "most played" chart: one row per game per Steam rollup date.
with ranks as (

    select
        rank.value:appid::int                                          as app_id,
        to_timestamp_ntz(record:payload:response:rollup_date::int)::date as rollup_date,
        rank.value:rank::int                                           as weekly_rank,
        -- Steam uses a non-positive rank for games that were not on last week's chart
        iff(rank.value:last_week_rank::int > 0, rank.value:last_week_rank::int, null) as last_week_rank,
        record:extracted_at::timestamp_ntz                             as extracted_at
    from {{ source('raw', 'charts') }},
        lateral flatten(input => record:payload:response:ranks) as rank
    where record:endpoint::string = 'most_played'

)

select *
from ranks
qualify row_number() over (partition by app_id, rollup_date order by extracted_at desc) = 1
