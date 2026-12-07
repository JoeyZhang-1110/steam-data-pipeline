-- Player count history. Incremental: each hourly run adds only new snapshots.
{{ config(materialized='incremental', unique_key=['app_id', 'snapshot_at']) }}

select
    app_id,
    snapshot_at,
    player_rank,
    players,
    peak_players_today
from {{ ref('stg_player_counts') }}
{% if is_incremental() %}
where snapshot_at > (select coalesce(max(snapshot_at), '1970-01-01') from {{ this }})
{% endif %}
