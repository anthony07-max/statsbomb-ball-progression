"""Ball progression analysis: teams, possessions and players across World Cup 2022, Euro 2024 and Copa America 2024.

Writes tables to data/processed/ and charts to charts/, and prints the numbers quoted in the README.
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mplsoccer import Pitch
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
P, C = ROOT / "data" / "processed", ROOT / "charts"
MIN_MINUTES = 270
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})


def main():
    C.mkdir(exist_ok=True)
    a = pd.read_parquet(P / "actions.parquet")
    s = pd.read_parquet(P / "shots.parquet")
    pm = pd.read_csv(P / "player_match.csv")
    mt = pd.read_csv(P / "matches.csv")
    F = {}

    # sanity: team minutes per match
    tm = pm.groupby(["match_id", "team"]).minutes.sum()
    F["team_minutes_median"] = round(float(tm.median() / 11), 1)

    # ---------------- team-match table
    prog = a[a.progressive]
    g = ["match_id", "tournament", "team"]
    tmx = (a.groupby(g).agg(passes_carries=("type", "size"),
                            fwd_yards=("forward_yards", "sum"),
                            final_third_entries=("final_third_entry", "sum"),
                            box_entries=("box_entry", "sum"))
           .join(prog.groupby(g).agg(prog_actions=("type", "size"),
                                     prog_passes=("type", lambda t: (t == "Pass").sum()),
                                     prog_carries=("type", lambda t: (t == "Carry").sum())))
           .join(s.groupby(g).agg(npxg=("xg", "sum"), shots=("xg", "size")))
           .fillna(0).reset_index())
    opp = tmx[["match_id", "team", "prog_actions", "npxg"]].rename(
        columns={"team": "opp", "prog_actions": "opp_prog", "npxg": "opp_npxg"})
    tmx = tmx.merge(opp, on="match_id").query("team != opp")
    tmx.to_csv(P / "team_match.csv", index=False)

    r, p = stats.pearsonr(tmx.prog_actions, tmx.npxg)
    F["team_match_r_prog_npxg"] = [round(r, 2), float(f"{p:.1e}")]
    r2, _ = stats.pearsonr(tmx.passes_carries, tmx.npxg)
    F["team_match_r_volume_npxg"] = round(r2, 2)
    rb, _ = stats.pearsonr(tmx.box_entries, tmx.npxg)
    F["team_match_r_box_npxg"] = round(rb, 2)
    # within-match: did the side that progressed more create more?
    tmx["prog_diff"] = tmx.prog_actions - tmx.opp_prog
    tmx["xg_diff"] = tmx.npxg - tmx.opp_npxg
    one = tmx.sort_values("team").drop_duplicates("match_id")
    rd, pd_ = stats.pearsonr(one.prog_diff, one.xg_diff)
    F["within_match_r"] = [round(rd, 2), float(f"{pd_:.1e}")]
    dec = one[one.prog_diff != 0]
    won_xg = ((dec.prog_diff > 0) == (dec.xg_diff > 0)).mean()
    F["more_prog_side_won_xg_pct"] = round(100 * won_xg, 1)
    F["n_team_matches"] = len(tmx)
    q = pd.qcut(tmx.prog_actions, 4, labels=["Q1 fewest", "Q2", "Q3", "Q4 most"])
    F["npxg_by_prog_quartile"] = tmx.groupby(q, observed=True).npxg.mean().round(2).to_dict()
    F["prog_by_quartile_range"] = tmx.groupby(q, observed=True).prog_actions.agg(["min", "max"]).astype(int).to_dict("index")

    fig, ax = plt.subplots(figsize=(8, 5.5))
    for t, col in zip(["World Cup 2022", "Euro 2024", "Copa America 2024"], ["#1f77b4", "#d62728", "#2ca02c"]):
        d = tmx[tmx.tournament == t]
        ax.scatter(d.prog_actions, d.npxg, s=14, alpha=.55, label=t, color=col)
    b = np.polyfit(tmx.prog_actions, tmx.npxg, 1)
    xs = np.linspace(tmx.prog_actions.min(), tmx.prog_actions.max(), 50)
    ax.plot(xs, np.polyval(b, xs), color="black", lw=1.5)
    ax.set(xlabel="Progressive passes + carries in the match", ylabel="Non-penalty xG",
           title=f"More progression, more chances (r = {r:.2f}, {len(tmx)} team-matches)")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(C / "01_progression_vs_npxg.png"); plt.close(fig)

    # ---------------- team-tournament table
    tt = tmx.groupby(["tournament", "team"]).agg(
        matches=("match_id", "size"), prog=("prog_actions", "mean"), prog_carries=("prog_carries", "mean"),
        prog_passes=("prog_passes", "mean"), box=("box_entries", "mean"), npxg=("npxg", "mean"),
        npxg_against=("opp_npxg", "mean"), opp_prog=("opp_prog", "mean")).reset_index()
    tt["carry_share"] = tt.prog_carries / tt.prog
    tt.round(3).to_csv(P / "team_tournament.csv", index=False)
    F["top_teams_prog_per_match"] = (tt.sort_values("prog", ascending=False).head(6)
                                     [["tournament", "team", "prog", "npxg"]].round(2).to_dict("records"))
    F["bottom_teams_prog_per_match"] = (tt.sort_values("prog").head(4)
                                        [["tournament", "team", "prog", "npxg"]].round(2).to_dict("records"))
    F["tournament_avgs"] = (tmx.groupby("tournament").agg(prog=("prog_actions", "mean"),
                            carry_share=("prog_carries", "sum"), total=("prog_actions", "sum"),
                            npxg=("npxg", "mean")).assign(carry_share=lambda d: d.carry_share / d.total)
                            .drop(columns="total").round(3).to_dict("index"))
    champs = {"World Cup 2022": "Argentina", "Euro 2024": "Spain", "Copa America 2024": "Argentina"}
    F["champions"] = {}
    for t, team in champs.items():
        d = tt[tt.tournament == t].sort_values("prog", ascending=False).reset_index(drop=True)
        i = d.index[d.team == team][0]
        F["champions"][t] = {"team": team, "rank_prog": int(i + 1), "of": len(d), "prog": round(d.prog[i], 1),
                             "npxg": round(d.npxg[i], 2), "npxg_against": round(d.npxg_against[i], 2)}

    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    for ax, t in zip(axes, champs):
        d = tt[tt.tournament == t].sort_values("prog").tail(12)
        ax.barh(d.team, d.prog_passes, color="#1f77b4", label="Progressive passes")
        ax.barh(d.team, d.prog_carries, left=d.prog_passes, color="#ff7f0e", label="Progressive carries")
        ax.set_title(f"{t}: top 12 by progressive actions / match", fontsize=10)
    axes[0].legend(frameon=False, loc="lower right")
    fig.tight_layout(); fig.savefig(C / "02_team_progression_rankings.png"); plt.close(fig)

    # ---------------- possessions: does a progressive action lead to a shot?
    a["poss_key"] = a.match_id.astype(str) + "_" + a.possession.astype(str)
    s["poss_key"] = s.match_id.astype(str) + "_" + s.possession.astype(str)
    pos = a.groupby(["poss_key", "team"]).agg(n=("type", "size"), prog=("progressive", "sum"),
                                              prog_carry=("progressive", lambda x: (x & (a.loc[x.index, "type"] == "Carry")).sum()),
                                              box=("box_entry", "sum")).reset_index()
    shot_poss = s.groupby(["poss_key", "team"]).xg.sum()
    pos = pos.join(shot_poss, on=["poss_key", "team"]).fillna({"xg": 0})
    pos["shot"] = pos.xg > 0
    pos = pos[pos.n >= 2]  # ignore one-touch "possessions"
    F["possessions"] = int(len(pos))
    F["shot_rate_with_prog"] = round(100 * pos[pos.prog > 0].shot.mean(), 1)
    F["shot_rate_without_prog"] = round(100 * pos[pos.prog == 0].shot.mean(), 1)
    F["xg_per_poss_with_prog"] = round(pos[pos.prog > 0].xg.mean(), 3)
    F["xg_per_poss_without_prog"] = round(pos[pos.prog == 0].xg.mean(), 3)
    F["share_poss_with_prog"] = round(100 * (pos.prog > 0).mean(), 1)
    F["share_of_npxg_from_prog_poss"] = round(100 * pos[pos.prog > 0].xg.sum() / pos.xg.sum(), 1)
    by_n = pos.assign(k=pos.prog.clip(upper=4)).groupby("k").agg(possessions=("shot", "size"),
                                                                 shot_rate=("shot", "mean"), xg=("xg", "mean"))
    by_n["shot_rate"] *= 100
    by_n.round(3).to_csv(P / "possession_shot_rate.csv")
    F["shot_rate_by_n_prog"] = by_n.shot_rate.round(1).to_dict()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.bar(["0", "1", "2", "3", "4+"], by_n.shot_rate, color="#2ca02c")
    for i, v in enumerate(by_n.shot_rate):
        ax.text(i, v + .5, f"{v:.1f}%", ha="center")
    ax.set(xlabel="Progressive actions in the possession", ylabel="% of possessions ending in a shot",
           title=f"Each extra progressive action raises the shot rate ({len(pos):,} possessions)")
    fig.tight_layout(); fig.savefig(C / "03_possession_shot_rate.png"); plt.close(fig)

    # ---------------- players per 90
    mins = pm.groupby(["player_id", "name", "group"], as_index=False).agg(minutes=("minutes", "sum"),
                                                                         matches=("match_id", "nunique"),
                                                                         team=("team", "first"),
                                                                         tournament=("tournament", lambda x: ", ".join(sorted(set(x)))))
    pa = a.groupby("player_id").agg(prog_passes=("progressive", lambda x: (x & (a.loc[x.index, "type"] == "Pass")).sum()),
                                    prog_carries=("progressive", lambda x: (x & (a.loc[x.index, "type"] == "Carry")).sum()),
                                    box_entries=("box_entry", "sum"), fwd_yards=("forward_yards", "sum"))
    pl = mins.join(pa, on="player_id").fillna(0)
    pl = pl[(pl.minutes >= MIN_MINUTES) & (pl.group != "GK")].copy()
    for c in ["prog_passes", "prog_carries", "box_entries", "fwd_yards"]:
        pl[c + "_p90"] = pl[c] / pl.minutes * 90
    pl["prog_p90"] = pl.prog_passes_p90 + pl.prog_carries_p90
    pl["carry_share"] = pl.prog_carries / (pl.prog_passes + pl.prog_carries)
    pl = pl.sort_values("prog_p90", ascending=False)
    pl.round(3).to_csv(P / "players.csv", index=False)
    F["n_players"] = len(pl)
    cols = ["name", "team", "group", "minutes", "prog_p90", "prog_passes_p90", "prog_carries_p90"]
    F["top_players"] = pl.head(10)[cols].round(2).to_dict("records")
    F["top_by_group"] = {gname: d.head(3)[cols].round(2).to_dict("records") for gname, d in pl.groupby("group")}
    F["median_prog_p90_by_group"] = pl.groupby("group").prog_p90.median().round(2).to_dict()
    F["carry_share_by_group"] = (pl.groupby("group").prog_carries.sum() /
                                 (pl.groupby("group").prog_carries.sum() + pl.groupby("group").prog_passes.sum())).round(3).to_dict()
    F["top_carriers"] = pl.sort_values("prog_carries_p90", ascending=False).head(5)[cols].round(2).to_dict("records")
    F["top_passers"] = pl.sort_values("prog_passes_p90", ascending=False).head(5)[cols].round(2).to_dict("records")
    rpc, _ = stats.pearsonr(pl.prog_passes_p90, pl.prog_carries_p90)
    F["player_r_pass_vs_carry"] = round(rpc, 2)

    colors = {"CB": "#1f77b4", "FB/WB": "#17becf", "DM/CM": "#2ca02c", "W/AM": "#ff7f0e", "FW": "#d62728"}
    fig, ax = plt.subplots(figsize=(9, 6.5))
    for gname, d in pl.groupby("group"):
        ax.scatter(d.prog_passes_p90, d.prog_carries_p90, s=16, alpha=.6, color=colors[gname], label=gname)
    lab = pd.concat([pl.nlargest(6, "prog_passes_p90"), pl.nlargest(6, "prog_carries_p90")]).drop_duplicates("player_id")
    for _, rw in lab.iterrows():
        ax.annotate(rw["name"], (rw.prog_passes_p90, rw.prog_carries_p90), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set(xlabel="Progressive passes per 90", ylabel="Progressive carries per 90",
           title=f"Passers vs carriers ({len(pl)} outfield players, {MIN_MINUTES}+ minutes)")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(C / "04_player_passers_vs_carriers.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    top = pl.head(15).iloc[::-1]
    ax.barh(top["name"] + " (" + top.team + ")", top.prog_passes_p90, color="#1f77b4", label="Passes")
    ax.barh(top["name"] + " (" + top.team + ")", top.prog_carries_p90, left=top.prog_passes_p90, color="#ff7f0e", label="Carries")
    ax.set(xlabel="Progressive actions per 90", title="Top 15 ball progressors")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(C / "05_top_progressors.png"); plt.close(fig)

    # pitch heatmap of where progressive actions start, by type
    pitch = Pitch(pitch_type="statsbomb", line_zorder=2, pitch_color="white", line_color="#888")
    fig, axes = pitch.draw(nrows=1, ncols=2, figsize=(13, 4.8))
    for ax, t in zip(axes, ["Pass", "Carry"]):
        d = prog[prog.type == t]
        st = pitch.bin_statistic(d.x, d.y, statistic="count", bins=(12, 8))
        st["statistic"] = st["statistic"] / st["statistic"].sum() * 100
        pitch.heatmap(st, ax=ax, cmap="Blues", edgecolors="white")
        pitch.label_heatmap(st, ax=ax, str_format="{:.1f}", fontsize=7, color="black", ha="center", va="center")
        ax.set_title(f"Where progressive {t.lower()}es start (% of {len(d):,}); attacking left to right" if t == "Pass"
                     else f"Where progressive carries start (% of {len(d):,})", fontsize=10)
    fig.savefig(C / "06_progression_start_zones.png", bbox_inches="tight"); plt.close(fig)
    F["prog_total"] = int(len(prog)); F["prog_carry_share_overall"] = round(float((prog.type == "Carry").mean()), 3)
    F["prog_start_own_half_pct"] = round(100 * float((prog.x < 60).mean()), 1)

    (P / "key_findings.json").write_text(json.dumps(F, indent=2, default=str))
    print(json.dumps(F, indent=1, default=str))


if __name__ == "__main__":
    main()
