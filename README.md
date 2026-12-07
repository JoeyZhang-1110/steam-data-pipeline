# Steam Pulse: an end-to-end game popularity pipeline

What are people playing on Steam right now, and do they still like it? This project pulls live player counts, store details and review history for Steam's most popular games into Snowflake, models them with dbt, and serves an interactive Streamlit app.

```mermaid
flowchart LR
    A[Steam APIs] -->|Python| B[(Snowflake RAW<br/>JSON)]
    B -->|dbt| C[(STAGING<br/>views)]
    C -->|dbt| D[(ANALYTICS<br/>tables)]
    D --> E[Streamlit app]
    F[Airflow] -.hourly / daily.-> B
    F -.-> C
```

## The app

| Tab | Question it answers |
|---|---|
| Playing now | Which games have the most players, and does popularity go with good reviews? |
| Player sentiment | Which games' recent reviews differ most from their lifetime rating? |
| Compare games | How have reviews and player counts changed over time for up to five games? |
| Data table | The numbers behind the charts |

Genre and price filters apply to everything except the Compare tab, which has its own game picker.

## Data sources

All are public Steam endpoints that need no API key.

| Endpoint | Provides | Refreshed |
|---|---|---|
| `ISteamChartsService/GetGamesByConcurrentPlayers` | Top 100 games by players in game | Hourly |
| `ISteamChartsService/GetMostPlayedGames` | Top 100 for the week, with last week's rank | Hourly |
| `store.steampowered.com/api/appdetails` | Name, genre, US price, release date | Daily |
| `store.steampowered.com/appreviewhistogram` | Positive and negative reviews over each game's life | Daily |

## dbt models

| Model | Type | One row per |
|---|---|---|
| `stg_player_counts`, `stg_weekly_ranks`, `stg_games`, `stg_reviews` | view | flattened, de-duplicated raw JSON |
| `dim_games` | table | game |
| `fct_player_counts` | incremental table | game and snapshot |
| `fct_monthly_reviews` | table | game and month |
| `mart_game_overview` | table | game, with current players, price and sentiment |

Tests cover keys, relationships, accepted values and ranges. Run `dbt docs generate` for column docs and lineage.

## Repository layout

```
pipeline/        extract from Steam, load to Snowflake
sql/             one-time Snowflake setup
dbt/             dbt project (staging and marts)
streamlit_app/   Streamlit app
airflow/         DAGs and a local start script
tests/           unit tests for the extract code
```

## Run it

You need Python 3.11+ and a Snowflake account with [key-pair authentication](https://docs.snowflake.com/en/user-guide/key-pair-auth) (unencrypted key).

```bash
pip install -r requirements.txt
cp .env.example .env                  # then fill in your Snowflake details

python -m pipeline.setup_snowflake    # create database, schemas, raw tables
python -m pipeline.run --mode full    # extract + load, about 10 minutes

dotenv run -- dbt deps  --project-dir dbt --profiles-dir dbt
dotenv run -- dbt build --project-dir dbt --profiles-dir dbt   # models + tests

streamlit run streamlit_app/app.py
python -m pytest                      # unit tests
```

### Airflow

Airflow needs Linux or WSL. It gets its own environment because its dependencies conflict with dbt's.

```bash
uv venv ~/steam-airflow --python 3.12
uv pip install --python ~/steam-airflow/bin/python apache-airflow==3.1.0 apache-airflow-providers-standard \
  --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.1.0/constraints-3.12.txt
uv venv ~/steam-pipeline --python 3.12
uv pip install --python ~/steam-pipeline/bin/python -r requirements.txt

SNOWFLAKE_PRIVATE_KEY_PATH=/path/to/key.p8 bash airflow/start_airflow.sh    # http://localhost:8080
```

| DAG | Schedule (UTC) | Tasks |
|---|---|---|
| `steam_hourly` | Every hour at :05 | load charts, then `dbt build` |
| `steam_daily` | 06:30 | load charts, details and reviews, then `dbt build` |

## Design choices

- **ELT with raw JSON.** API responses are stored unchanged as `VARIANT`, so a modeling mistake is fixed by re-running dbt, not by calling the API again.
- **Append-only raw data.** Each run adds rows and staging keeps the newest, so re-running is safe.
- **Fail loudly.** A few unavailable games are skipped, but a run stops if more than 20% fail, if a chart is empty, or if Snowflake loads fewer rows than were sent.

## Limitations

- Steam's charts only list the top 100, so a game's player history has gaps whenever it drops off.
- Player history starts when this pipeline first ran (December 2026). Review history goes back to each game's release.
- Steam groups newer games' reviews by week. Those weeks are counted in the month they start in.
