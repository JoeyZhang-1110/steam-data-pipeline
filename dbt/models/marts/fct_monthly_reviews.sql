-- Review volume and sentiment per game per month, over each game's lifetime.
-- Weekly rollups (newer games) are assigned to the month their week starts in.
with monthly as (

    select
        app_id,
        date_trunc('month', period_start)::date as review_month,
        -- a game switches from weekly to monthly rollups as it ages; after the
        -- switch both exist in the raw history, so never add them together
        period_type,
        sum(positive_reviews)                   as positive_reviews,
        sum(negative_reviews)                   as negative_reviews,
        max(extracted_at)                       as extracted_at
    from {{ ref('stg_reviews') }}
    where period_type in ('week', 'month')
    group by 1, 2, 3
    qualify row_number() over (
        partition by app_id, review_month order by max(extracted_at) desc, period_type
    ) = 1

)

select
    app_id,
    review_month,
    positive_reviews,
    negative_reviews,
    positive_reviews + negative_reviews                                 as total_reviews,
    round(positive_reviews / nullif(total_reviews, 0), 4)               as positive_rate,
    review_month = date_trunc('month', extracted_at)::date              as is_partial_month
from monthly
