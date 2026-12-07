-- One row per game ever seen on a chart. A game can chart before its store
-- details are fetched (or have none), so details are left-joined.
with charted as (

    select app_id from {{ ref('stg_player_counts') }}
    union
    select app_id from {{ ref('stg_weekly_ranks') }}

)

select
    charted.app_id,
    coalesce(g.game_name, 'App ' || charted.app_id)          as game_name,
    g.app_id is not null                                     as has_store_details,
    g.app_type,
    -- Steam lists genres by id, not importance, so there is no "main" genre: keep all.
    -- "Free To Play" is listed as a genre but describes price, so it is dropped.
    coalesce(nullif(array_to_string(
        transform(
            filter(g.genres, x -> x:description::string <> 'Free To Play'),
            x -> x:description::string
        ), ', '), ''), 'Unknown')                            as genres,
    g.developer,
    g.publisher,
    g.release_date,
    g.is_free,
    g.price_usd,
    g.list_price_usd,
    g.discount_pct,
    case
        when g.is_free then 'Free'
        when g.price_usd is null then 'Unknown'
        when g.price_usd < 20 then 'Under $20'
        when g.price_usd < 40 then '$20 to $39.99'
        else '$40 and up'
    end                                                      as price_tier,
    g.metacritic_score,
    g.header_image_url
from charted
left join {{ ref('stg_games') }} as g on charted.app_id = g.app_id
