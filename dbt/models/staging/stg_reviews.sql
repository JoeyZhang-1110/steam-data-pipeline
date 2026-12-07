-- Review counts per game and period. Each API response holds two series:
--   rollups: full history, by month (or by week for newer games)
--   recent:  the last 30 days, by day
with histograms as (

    select
        record:app_id::int                                   as app_id,
        record:payload:results                               as results,
        record:extracted_at::timestamp_ntz                   as extracted_at
    from {{ source('raw', 'review_histograms') }}

),

periods as (

    select app_id, extracted_at, results:rollup_type::string as period_type, r.value as period
    from histograms, lateral flatten(input => results:rollups) as r

    union all

    select app_id, extracted_at, 'day' as period_type, r.value as period
    from histograms, lateral flatten(input => results:recent) as r

)

select
    app_id,
    period_type,
    to_timestamp_ntz(period:date::int)::date   as period_start,
    period:recommendations_up::int             as positive_reviews,
    period:recommendations_down::int           as negative_reviews,
    extracted_at
from periods
-- counts for recent periods keep growing; keep the newest pull
qualify row_number() over (
    partition by app_id, period_type, period_start order by extracted_at desc
) = 1
