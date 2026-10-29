"""Download StatsBomb Open Data events and lineups for three international tournaments:
FIFA World Cup 2022, UEFA Euro 2024 and Copa America 2024 (every match of each is in the open data).

Source: StatsBomb Open Data, https://github.com/statsbomb/open-data (free for non-commercial use,
StatsBomb must be credited). Each event file is reduced on the fly to the passes, carries and shots this
project needs, and saved as one parquet file per tournament in data/raw/ with the lineups alongside.
Re-running skips tournaments that are already downloaded.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
import requests

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
COMPETITIONS = [
    (43, 106, "world_cup_2022"),
    (55, 282, "euro_2024"),
    (223, 282, "copa_america_2024"),
]
SESSION = requests.Session()


def get(url):
    err = None
    for _ in range(5):
        try:
            r = SESSION.get(url, timeout=120)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # network hiccup: retry
            err = e
    raise err


def reduce_match(mid):
    rows, last = [], {}
    for e in get(f"{BASE}/events/{mid}.json"):
        t = e["type"]["name"]
        p = e["period"]
        last[p] = max(last.get(p, 0), e["minute"] * 60 + e["second"])
        if t not in ("Pass", "Carry", "Shot"):
            continue
        sub = e.get(t.lower(), {}) or {}
        loc = e.get("location") or [None, None]
        end = sub.get("end_location") or [None, None]
        rows.append({
            "match_id": mid, "index": e["index"], "period": p,
            "t": e["minute"] * 60 + e["second"], "type": t, "team": e["team"]["name"],
            "player_id": (e.get("player") or {}).get("id"), "player": (e.get("player") or {}).get("name"),
            "position": (e.get("position") or {}).get("name"),
            "possession": e["possession"], "play_pattern": e["play_pattern"]["name"],
            "x": loc[0], "y": loc[1], "end_x": end[0], "end_y": end[1],
            "subtype": (sub.get("type") or {}).get("name"), "outcome": (sub.get("outcome") or {}).get("name"),
            "xg": sub.get("statsbomb_xg"),
        })
    return rows, last


def lineup_rows(mid, last):
    rows = []
    for team in get(f"{BASE}/lineups/{mid}.json"):
        for pl in team["lineup"]:
            for pos in pl.get("positions", []):
                rows.append({"match_id": mid, "team": team["team_name"], "player_id": pl["player_id"],
                             "player": pl["player_name"], "nickname": pl.get("player_nickname"),
                             "position": pos["position"], "from": pos["from"], "to": pos["to"],
                             "from_period": pos["from_period"], "to_period": pos["to_period"],
                             "start_reason": pos["start_reason"], "end_reason": pos["end_reason"]})
    periods = [{"match_id": mid, "period": p, "end_t": s} for p, s in last.items()]
    return rows, periods


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for cid, sid, label in COMPETITIONS:
        out = RAW / f"{label}_events.parquet"
        if out.exists():
            print(f"{label}: already downloaded")
            continue
        matches = get(f"{BASE}/matches/{cid}/{sid}.json")
        mdf = pd.json_normalize(matches)[["match_id", "match_date", "home_team.home_team_name",
                                          "away_team.away_team_name", "home_score", "away_score",
                                          "competition_stage.name"]]
        mdf.columns = ["match_id", "date", "home", "away", "home_score", "away_score", "stage"]
        ids = mdf.match_id.tolist()
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(reduce_match, ids))
        ev = pd.DataFrame([r for rows, _ in res for r in rows])
        with ThreadPoolExecutor(8) as ex:
            lres = list(ex.map(lambda a: lineup_rows(*a), zip(ids, [l for _, l in res])))
        lu = pd.DataFrame([r for rows, _ in lres for r in rows])
        per = pd.DataFrame([r for _, ps in lres for r in ps])
        mdf.to_csv(RAW / f"{label}_matches.csv", index=False)
        lu.to_csv(RAW / f"{label}_lineups.csv", index=False)
        per.to_csv(RAW / f"{label}_periods.csv", index=False)
        ev.to_parquet(out, index=False)
        print(f"{label}: {len(ids)} matches, {len(ev):,} events")


if __name__ == "__main__":
    main()
