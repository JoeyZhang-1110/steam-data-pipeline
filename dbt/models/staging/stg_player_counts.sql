-- Top-100 "players in game now" chart: one row per game per Steam chart update.
with ranks as (

    select
        rank.value:appid::int                                        as app_id,
        to_timestamp_ntz(record:payload:response:last_update::int)   as snapshot_at,
        rank.value:rank::int                                         as player_rank,
        rank.value:concurrent_in_game::int                           as players,
        rank.value:peak_in_game::int                                 as peak_players_today,
        record:extracted_at::timestamp_ntz                           as extracted_at
    from {{ source('raw', 'charts') }},
        lateral flatten(input => record:payload:response:ranks) as rank
    where record:endpoint::string = 'concurrent_players'

)

select *
from ranks
-- two pulls can return the same Steam update; keep one
qualify row_number() over (partition by app_id, snapshot_at order by extracted_at desc) = 1
