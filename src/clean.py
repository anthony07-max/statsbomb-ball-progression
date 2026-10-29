"""Clean the raw StatsBomb extracts into analysis tables.

Outputs (data/processed/):
- actions.parquet      open-play passes and carries, flagged progressive / final-third entry / box entry
- shots.parquet        non-penalty shots with StatsBomb xG
- player_match.csv     minutes played per player per match (from lineup position spells)
- matches.csv          all 147 matches with tournament label

Progressive action (used throughout): an open-play completed pass or a carry that
  * starts outside the team's own defending 40% of the pitch (x >= 48 on StatsBomb's 120 x 80 pitch), and
  * ends at least 25% closer to the centre of the opponent's goal (120, 40) than it started, and
  * moves the ball at least 5 yards towards the goal line,
  or any completed open-play pass / carry that enters the penalty area from outside it.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
TOURNAMENTS = {"world_cup_2022": "World Cup 2022", "euro_2024": "Euro 2024", "copa_america_2024": "Copa America 2024"}
SET_PIECES = {"Free Kick", "Corner", "Throw-in", "Goal Kick", "Kick Off"}
GROUPS = {
    "Goalkeeper": "GK",
    "Center Back": "CB", "Left Center Back": "CB", "Right Center Back": "CB",
    "Left Back": "FB/WB", "Right Back": "FB/WB", "Left Wing Back": "FB/WB", "Right Wing Back": "FB/WB",
    "Center Defensive Midfield": "DM/CM", "Left Defensive Midfield": "DM/CM", "Right Defensive Midfield": "DM/CM",
    "Center Midfield": "DM/CM", "Left Center Midfield": "DM/CM", "Right Center Midfield": "DM/CM",
    "Left Midfield": "W/AM", "Right Midfield": "W/AM", "Left Wing": "W/AM", "Right Wing": "W/AM",
    "Center Attacking Midfield": "W/AM", "Left Attacking Midfield": "W/AM", "Right Attacking Midfield": "W/AM",
    "Center Forward": "FW", "Left Center Forward": "FW", "Right Center Forward": "FW", "Secondary Striker": "FW",
}


def in_box(x, y):
    return (x >= 102) & (y >= 18) & (y <= 62)


def clock(s):
    m, sec = s.split(":")
    return int(m) * 60 + int(sec)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ev, lu, per, mt = [], [], [], []
    for key, label in TOURNAMENTS.items():
        e = pd.read_parquet(RAW / f"{key}_events.parquet"); e["tournament"] = label; ev.append(e)
        l = pd.read_csv(RAW / f"{key}_lineups.csv"); lu.append(l)
        per.append(pd.read_csv(RAW / f"{key}_periods.csv"))
        m = pd.read_csv(RAW / f"{key}_matches.csv"); m["tournament"] = label; mt.append(m)
    ev, lu, per, mt = (pd.concat(x, ignore_index=True) for x in (ev, lu, per, mt))
    ev = ev[ev.period <= 4]  # drop penalty shoot-outs

    # ---- actions
    a = ev[ev.type.isin(["Pass", "Carry"])].copy()
    a = a[~((a.type == "Pass") & (a.subtype.isin(SET_PIECES)))]
    a["completed"] = (a.type == "Carry") | a.outcome.isna()
    a = a[a.completed & a.end_x.notna()].copy()
    d0 = np.hypot(120 - a.x, 40 - a.y)
    d1 = np.hypot(120 - a.end_x, 40 - a.end_y)
    a["box_entry"] = ~in_box(a.x, a.y) & in_box(a.end_x, a.end_y)
    a["progressive"] = ((a.x >= 48) & (d1 <= 0.75 * d0) & (a.end_x - a.x >= 5)) | a.box_entry
    a["final_third_entry"] = (a.x < 80) & (a.end_x >= 80)
    a["forward_yards"] = (a.end_x - a.x).clip(lower=0)
    a.drop(columns=["xg", "completed"]).to_parquet(OUT / "actions.parquet", index=False)

    s = ev[(ev.type == "Shot") & (ev.subtype != "Penalty")].copy()
    s.to_parquet(OUT / "shots.parquet", index=False)

    # ---- minutes played
    last = per[per.period <= 4].sort_values("period").groupby("match_id").last()
    end_clock = last.end_t
    lu["from_s"] = lu["from"].map(clock)
    lu["to_s"] = lu["to"].map(lambda v: clock(v) if isinstance(v, str) else np.nan)
    lu["to_s"] = lu.to_s.fillna(lu.match_id.map(end_clock))
    lu["minutes"] = ((lu.to_s - lu.from_s) / 60).clip(lower=0)
    lu["group"] = lu.position.map(GROUPS)
    lu["name"] = lu.nickname.fillna(lu.player)
    main_pos = (lu.groupby(["player_id", "group"]).minutes.sum().reset_index()
                .sort_values("minutes").groupby("player_id").last().group)
    pm = lu.groupby(["match_id", "team", "player_id", "name"], as_index=False).minutes.sum()
    pm["group"] = pm.player_id.map(main_pos)
    pm = pm.merge(mt[["match_id", "tournament"]], on="match_id")
    pm.to_csv(OUT / "player_match.csv", index=False)
    mt.to_csv(OUT / "matches.csv", index=False)
    print(f"{len(mt)} matches, {len(a):,} completed open-play passes/carries, "
          f"{int(a.progressive.sum()):,} progressive, {len(s):,} non-penalty shots, "
          f"{pm.player_id.nunique()} players")


if __name__ == "__main__":
    main()
