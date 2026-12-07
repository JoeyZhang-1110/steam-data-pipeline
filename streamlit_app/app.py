"""Steam Pulse: what people play on Steam, and whether they still like it.

Run from the repository root:  streamlit run streamlit_app/app.py
"""

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).parents[1]))
from pipeline.load import connect  # noqa: E402

BLUE, ORANGE, RED, INK, GRID = "#257de0", "#f47230", "#dc3c3d", "#666666", "#e7e7e7"
# Fixed order, chosen to stay distinguishable for colorblind readers
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
MIN_RECENT_REVIEWS = 100  # below this a 30-day positive rate is mostly noise

st.set_page_config(page_title="Steam Pulse", page_icon="🎮", layout="wide")


# ---------- data ----------
@st.cache_resource(ttl=3600, show_spinner=False)
def connection():
    # Opening a connection is the slow part, so reuse it (renewed hourly).
    return connect(database="STEAM_DW", schema="ANALYTICS")


@st.cache_data(ttl=600, show_spinner="Querying Snowflake...")
def query(sql: str) -> pd.DataFrame:
    df = connection().cursor().execute(sql).fetch_pandas_all()
    df.columns = df.columns.str.lower()
    return df


def load_overview() -> pd.DataFrame:
    df = query("select * from mart_game_overview")
    numeric = ["price_usd", "players", "peak_players_today", "lifetime_reviews", "recent_reviews",
               "lifetime_positive_rate", "recent_positive_rate", "sentiment_shift"]
    df[numeric] = df[numeric].apply(pd.to_numeric).astype(float)
    return df


# ---------- chart helpers ----------
def style(fig: go.Figure, height: int, **layout) -> go.Figure:
    fig.update_layout(
        height=height, template="plotly_white", margin=dict(l=10, r=30, t=10, b=10),
        font=dict(family="system-ui, 'Segoe UI', sans-serif", color=INK), **layout)
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def hbar(df, x, text, colors, hover, axis_format) -> go.Figure:
    # y is the app id (names are not unique); names are shown as tick labels
    ids = df["app_id"].astype(str)
    fig = go.Figure(go.Bar(
        x=df[x], y=ids, orientation="h", marker_color=colors, text=text,
        textposition="outside", cliponaxis=False, hovertext=hover, hoverinfo="text"))
    fig.update_yaxes(type="category", autorange="reversed", tickvals=ids, ticktext=df["game_name"], showgrid=False)
    fig.update_xaxes(tickformat=axis_format)
    return style(fig, 90 + 27 * len(df), bargap=0.35, barcornerradius=4)


def line_chart(df, x, y, colors, names, y_format, y_title) -> go.Figure:
    fig = go.Figure()
    for app_id in colors:
        g = df[df["app_id"] == app_id].sort_values(x)
        fig.add_trace(go.Scatter(
            x=g[x], y=g[y], name=names[app_id], mode="lines+markers" if len(g) < 3 else "lines",
            line=dict(color=colors[app_id], width=2), marker=dict(size=8),
            hovertemplate=f"%{{y:{y_format}}}"))
    fig.update_yaxes(tickformat=y_format, title=y_title)
    return style(fig, 360, hovermode="x unified", showlegend=True,
                 legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0))


# ---------- page ----------
games = load_overview()
# Small tables, loaded whole so that picking other games needs no new query
all_monthly = query("select * from fct_monthly_reviews where not is_partial_month")
all_history = query("select app_id, snapshot_at, players from fct_player_counts")
on_chart = games.dropna(subset=["players"])

st.title("🎮 Steam Pulse")
st.caption(
    "What people are playing on Steam, and whether they still like it. "
    f"Player counts as of {on_chart['snapshot_at'].max():%b %d, %Y %H:%M} UTC.")

f1, f2 = st.columns(2)
genre_lists = games["genres"].str.split(", ")
genres = f1.multiselect("Genre", sorted(set(genre_lists.explode())), placeholder="All genres")
tiers = f2.multiselect("Price", [t for t in ["Free", "Under $20", "$20 to $39.99", "$40 and up", "Unknown"]
                                 if t in set(games["price_tier"])], placeholder="All prices")
view = games
if genres:
    # a game has several genres; match any of the selected ones
    view = view[genre_lists.map(lambda gs: not set(gs).isdisjoint(genres))]
if tiers:
    view = view[view["price_tier"].isin(tiers)]
playing = view.dropna(subset=["players"]).sort_values("players", ascending=False)

if view.empty:
    st.info("No games match these filters.")
    st.stop()

k1, k2, k3 = st.columns(3)
k1.metric("Playing now, top-100 games", f"{playing['players'].sum():,.0f}")
k2.metric("Games matching filters", f"{len(view)}")
total = playing["players"].sum()
free = playing.loc[playing["price_tier"] == "Free", "players"].sum()
k3.metric("Players in free games", f"{free / total:.0%}" if total else "n/a")

now_tab, mood_tab, compare_tab, data_tab = st.tabs(
    ["Playing now", "Player sentiment", "Compare games", "Data table"])

with now_tab:
    if playing.empty:
        st.info("None of these games are on the live top-100 chart right now.")
    else:
        st.subheader("Most played right now")
        n = st.slider("Number of games", 5, 30, 15)
        top = playing.head(n)
        hover = [f"<b>{r.game_name}</b><br>{r.players:,.0f} playing now<br>"
                 f"{r.peak_players_today:,.0f} peak today<br>{r.genres} · {r.price_tier}"
                 for r in top.itertuples()]
        st.plotly_chart(hbar(top, "players", [f"{p:,.0f}" for p in top["players"]], BLUE, hover, "~s"),
                        use_container_width=True)

        st.subheader("Does popularity mean people like it?")
        st.caption("Each dot is a game. Right = more players now (log scale). Up = better reviews over the last 30 days.")
        rated = playing[playing["recent_reviews"] >= MIN_RECENT_REVIEWS]
        fig = go.Figure()
        for label, color, part in [("Free", BLUE, rated[rated["price_tier"] == "Free"]),
                                   ("Paid", ORANGE, rated[~rated["price_tier"].isin(["Free", "Unknown"])])]:
            fig.add_trace(go.Scatter(
                x=part["players"], y=part["recent_positive_rate"], name=label, mode="markers",
                marker=dict(size=11, color=color, line=dict(color="white", width=2)),
                customdata=part[["game_name", "recent_reviews"]],
                hovertemplate="<b>%{customdata[0]}</b><br>%{x:,.0f} playing<br>%{y:.0%} positive "
                              "(%{customdata[1]:,.0f} recent reviews)<extra></extra>"))
        fig.update_xaxes(type="log", title="Players in game now", tickformat="~s", dtick=1)
        fig.update_yaxes(title="Positive reviews, last 30 days", tickformat=".0%")
        st.plotly_chart(style(fig, 460, showlegend=True, legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0)),
                        use_container_width=True)

with mood_tab:
    st.subheader("Whose reviews are changing the most?")
    st.caption("Positive rate over the last 30 days minus the game's lifetime rate, in percentage points. "
               f"Games with at least {MIN_RECENT_REVIEWS} recent reviews.")
    shift = view[view["recent_reviews"] >= MIN_RECENT_REVIEWS].dropna(subset=["sentiment_shift"])
    if shift.empty:
        st.info("None of these games have enough recent reviews.")
    else:
        shift = shift.sort_values("sentiment_shift", ascending=False)
        # ten largest moves each way (no overlap when few games are left)
        movers = pd.concat([shift[shift["sentiment_shift"] > 0].head(10), shift[shift["sentiment_shift"] < 0].tail(10)])
        points = movers.assign(points=movers["sentiment_shift"] * 100)
        hover = [f"<b>{r.game_name}</b><br>Last 30 days: {r.recent_positive_rate:.1%} positive<br>"
                 f"Lifetime: {r.lifetime_positive_rate:.1%}<br>{r.recent_reviews:,.0f} recent reviews"
                 for r in points.itertuples()]
        fig = hbar(points, "points", [f"{p:+.1f}" for p in points["points"]],
                   [BLUE if p > 0 else RED for p in points["points"]], hover, "+d")
        fig.update_xaxes(title="Change in positive rate (percentage points)")
        st.plotly_chart(fig, use_container_width=True)
        st.caption("🔵 Improving   🔴 Declining")

with compare_tab:
    st.subheader("Compare games over time")
    names = games.set_index("app_id")["game_name"].to_dict()
    # Options ignore the filters above, so a filter change never drops a selected game.
    options = games.sort_values("players", ascending=False)["app_id"].tolist()
    most_reviewed = games.nlargest(3, "lifetime_reviews")["app_id"].tolist()
    picked = st.multiselect("Games (up to 5)", options, default=most_reviewed, max_selections=5,
                            format_func=lambda a: names[a])
    # A game keeps its color while other games are added or removed.
    slots = {a: s for a, s in st.session_state.get("slots", {}).items() if a in picked}
    for a in picked:
        slots.setdefault(a, next(i for i in range(len(SERIES)) if i not in slots.values()))
    st.session_state["slots"] = slots
    colors = {a: SERIES[slots[a]] for a in picked}

    if picked:
        monthly = all_monthly[all_monthly["app_id"].isin(picked)].copy()
        monthly["review_month"] = pd.to_datetime(monthly["review_month"])
        monthly["positive_rate"] = monthly["positive_rate"].astype(float)
        if monthly.empty:
            st.info("No full months of reviews yet for these games.")
        else:
            lo, hi = (int(y) for y in (monthly["review_month"].dt.year.min(), monthly["review_month"].dt.year.max()))
            if lo < hi:
                years = st.slider("Years", lo, hi, (max(lo, hi - 4), hi))
                monthly = monthly[monthly["review_month"].dt.year.between(*years)]
            left, right = st.columns(2)
            left.markdown("**Positive reviews by month**")
            left.plotly_chart(line_chart(monthly, "review_month", "positive_rate", colors, names, ".0%", None),
                              use_container_width=True)
            right.markdown("**Number of reviews by month**")
            right.plotly_chart(line_chart(monthly, "review_month", "total_reviews", colors, names, ",.0f", None),
                               use_container_width=True)
        st.markdown("**Players in game** (recorded by this pipeline, UTC)")
        history = all_history[all_history["app_id"].isin(picked)]
        st.plotly_chart(line_chart(history, "snapshot_at", "players", colors, names, ",.0f", None),
                        use_container_width=True)

with data_tab:
    table = view.sort_values("players", ascending=False)[
        ["game_name", "genres", "price_usd", "players", "peak_players_today", "weekly_rank",
         "weekly_rank_change", "recent_positive_rate", "lifetime_positive_rate", "lifetime_reviews"]].copy()
    for c in ("recent_positive_rate", "lifetime_positive_rate"):
        table[c] *= 100
    pct = st.column_config.NumberColumn(format="%.1f%%")
    st.dataframe(table, hide_index=True, use_container_width=True, column_config={
        "price_usd": st.column_config.NumberColumn(format="$%.2f"),
        "recent_positive_rate": pct, "lifetime_positive_rate": pct})
