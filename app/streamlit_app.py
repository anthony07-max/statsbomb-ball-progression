"""Streamlit explorer: ball progression at World Cup 2022, Euro 2024 and Copa America 2024 (StatsBomb Open Data).
Run the pipeline first (./run_pipeline.sh), then: streamlit run app/streamlit_app.py
"""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import streamlit as st
from mplsoccer import Pitch

P = Path(__file__).resolve().parents[1] / "data" / "processed"
st.set_page_config(page_title="Ball progression explorer", layout="wide")


@st.cache_data
def load():
    return (pd.read_csv(P / "players.csv"), pd.read_csv(P / "team_tournament.csv"),
            pd.read_parquet(P / "actions.parquet", columns=["tournament", "team", "player_id", "type", "x", "y",
                                                             "end_x", "end_y", "progressive"]))


players, teams, actions = load()
st.title("Ball progression at three international tournaments")
st.caption("Data: StatsBomb Open Data (World Cup 2022, Euro 2024, Copa America 2024). "
           "Progressive = open-play completed pass or carry from outside the defending 40% that ends at least 25% "
           "closer to goal and 5+ yards further forward, or any entry into the box.")

tab1, tab2 = st.tabs(["Players", "Teams"])
with tab1:
    c1, c2 = st.columns([1, 3])
    groups = c1.multiselect("Position group", sorted(players.group.unique()), default=sorted(players.group.unique()))
    min_minutes = c1.slider("Minimum minutes", 270, 1200, 270, 30)
    d = players[players.group.isin(groups) & (players.minutes >= min_minutes)]
    fig = px.scatter(d, x="prog_passes_p90", y="prog_carries_p90", color="group", hover_name="name",
                     hover_data=["team", "minutes", "prog_p90"],
                     labels={"prog_passes_p90": "Progressive passes per 90", "prog_carries_p90": "Progressive carries per 90"})
    c2.plotly_chart(fig, width='stretch')
    st.dataframe(d[["name", "team", "group", "minutes", "prog_p90", "prog_passes_p90", "prog_carries_p90",
                    "box_entries_p90"]].round(2), width='stretch', hide_index=True)
    name = st.selectbox("Pitch map for a player", d.name.tolist())
    if name:
        pid = d.loc[d.name == name, "player_id"].iloc[0]
        pa = actions[(actions.player_id == pid) & actions.progressive]
        pitch = Pitch(pitch_type="statsbomb", pitch_color="white", line_color="#888")
        fig2, ax = pitch.draw(figsize=(9, 6))
        for t, col in [("Pass", "#1f77b4"), ("Carry", "#ff7f0e")]:
            q = pa[pa.type == t]
            pitch.arrows(q.x, q.y, q.end_x, q.end_y, ax=ax, color=col, width=1.5, alpha=.6, label=f"{t} ({len(q)})")
        ax.legend(loc="lower left")
        ax.set_title(f"{name}: progressive actions (attacking left to right)")
        st.pyplot(fig2)
        plt.close(fig2)
with tab2:
    t = st.selectbox("Tournament", sorted(teams.tournament.unique()))
    d = teams[teams.tournament == t].sort_values("prog", ascending=False)
    fig = px.scatter(d, x="prog", y="npxg", text="team", size="matches",
                     labels={"prog": "Progressive actions per match", "npxg": "Non-penalty xG per match"})
    fig.update_traces(textposition="top center")
    st.plotly_chart(fig, width='stretch')
    st.dataframe(d.round(2), width='stretch', hide_index=True)
