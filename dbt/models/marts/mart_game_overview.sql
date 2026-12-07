-- One row per game, everything the dashboard's overview needs.
with latest_players as (

    select *
    from {{ ref('fct_player_counts') }}
    qualify snapshot_at = max(snapshot_at) over ()

),

latest_rank as (

    select *
    from {{ ref('stg_weekly_ranks') }}
    qualify rollup_date = max(rollup_date) over ()

),

lifetime as (

    select app_id, sum(total_reviews) as lifetime_reviews,
        sum(positive_reviews) / nullif(sum(total_reviews), 0) as lifetime_positive_rate
    from {{ ref('fct_monthly_reviews') }}
    group by 1

),

recent as (

    -- 30-day window ending at each game's own latest pull
    select app_id,
        sum(positive_reviews + negative_reviews) as recent_reviews,
        sum(positive_reviews) / nullif(recent_reviews, 0) as recent_positive_rate
    from (
        select *
        from {{ ref('stg_reviews') }}
        where period_type = 'day'
        qualify period_start > dateadd(day, -30, max(period_start) over (partition by app_id))
    )
    group by 1

)

select
    g.*,
    p.snapshot_at,
    p.players,
    p.player_rank,
    p.peak_players_today,
    w.weekly_rank,
    w.last_week_rank,
    w.last_week_rank - w.weekly_rank                     as weekly_rank_change,
    l.lifetime_reviews,
    round(l.lifetime_positive_rate, 4)                   as lifetime_positive_rate,
    r.recent_reviews,
    round(r.recent_positive_rate, 4)                     as recent_positive_rate,
    round(r.recent_positive_rate - l.lifetime_positive_rate, 4) as sentiment_shift
from {{ ref('dim_games') }} as g
left join latest_players as p on g.app_id = p.app_id
left join latest_rank as w on g.app_id = w.app_id
left join lifetime as l on g.app_id = l.app_id
left join recent as r on g.app_id = r.app_id
