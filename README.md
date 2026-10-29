# Ball progression at the World Cup 2022, Euro 2024 and Copa America 2024

How do teams move the ball up the pitch, who does it best, and does it actually create chances? This project
uses **StatsBomb Open Data** event data for **all 147 matches** of the 2022 World Cup, Euro 2024 and Copa America
2024 to measure **progressive passes and carries** for every team and player. It tests how progression relates to
chance creation (non-penalty xG), shows where on the pitch progression starts, ranks players per 90 minutes by
position, and puts everything in a Streamlit explorer with pitch maps.

Author: Anthony Adusei-Poku ([@anthony07-max](https://github.com/anthony07-max))

![Progression vs npxG](charts/01_progression_vs_npxg.png)

## Key findings (147 matches, 294 team-matches, 11,191 progressive actions)

1. **Progression is a much better guide to chances than possession volume.** Across 294 team-matches, progressive
   actions correlate with non-penalty xG at **r = 0.58**, against **r = 0.36** for the raw number of completed passes
   and carries. Teams in the top quarter for progression (49+ per match) averaged **1.57 npxG**, against **0.62** for
   the bottom quarter (27 or fewer). Within a match, the side that progressed the ball more also created more xG
   **71.5%** of the time (r = 0.66 between the two differences).
2. **Possessions that include a progressive action end in a shot 30.1% of the time, against 2.8% for those that
   don't.** Only 35.8% of possessions (of 19,901 with two or more actions) contain one, but they produce **92.5%** of
   all non-penalty xG. The shot rate climbs with each extra progressive action: 21.5% with one, 40.9% with two and
   55.0% with four or more. (Box entries count as progressive, so part of this link is built in; see limitations.)
3. **Wingers carry, defenders pass.** 41% of progressive actions are carries overall, but the share ranges from
   **18% for centre-backs** to **57% for wingers/attacking midfielders** and **61% for forwards**. The top
   progressors per 90 (270+ minutes) are all wide carriers: **Jérémy Doku** (13.5, of which 11.7 carries),
   **Rafael Leão** (12.4), **Ousmane Dembélé** (11.4) and **Lamine Yamal** (11.0). The best progressive passers are
   **Jordi Alba** (7.3 per 90), **Kevin De Bruyne** (6.2) and **Hwang In-Beom** (6.0). Being a good passer says little
   about being a good carrier (r = 0.23 across 419 players).
4. **Progression doesn't win tournaments on its own.** Germany progressed the ball most of any team (67.3 per match
   at the 2022 World Cup) and went out in the group stage. Champions ranked **2nd of 24** (Spain, Euro 2024),
   **6th of 32** (Argentina, World Cup 2022) and **7th of 16** (Argentina, Copa America 2024). What the two Argentina
   sides shared was a strong defence: they allowed only **0.38** and **0.59** npxG per match.
5. **Most progression starts in midfield and wide areas.** Only 17.7% of progressive actions start in a team's own
   half (by definition nothing from the defending 40% counts). Progressive carries are concentrated down the
   touchlines in the attacking half, while progressive passes are spread evenly across the middle third.

| | |
|---|---|
| ![](charts/03_possession_shot_rate.png) | ![](charts/04_player_passers_vs_carriers.png) |
| ![](charts/05_top_progressors.png) | ![](charts/02_team_progression_rankings.png) |

![](charts/06_progression_start_zones.png)

## Method
All coordinates are on StatsBomb's 120 x 80 pitch, from the acting team's point of view (attacking left to right).
- **Progressive action**: an open-play completed pass (set pieces excluded) or a carry that starts at x >= 48
  (outside the team's defending 40%), ends at least **25% closer** to the centre of the opponent's goal (120, 40)
  and moves the ball at least **5 yards** towards the goal line; or any completed pass or carry that enters the
  penalty area from outside it. There is no single agreed definition; this one follows the common "25% closer to
  goal" approach and is written out in `src/clean.py` so it can be changed.
- **npxG**: StatsBomb's xG for every shot except penalties. Penalty shoot-outs are dropped.
- **Minutes played**: built from each player's position spells in the StatsBomb lineups, using the last event of
  the final period as the match end. Players are grouped by the position they played most (CB, FB/WB, DM/CM,
  W/AM, FW). Per-90 tables use outfield players with 270+ minutes, pooled across tournaments.
- **Possessions**: StatsBomb's possession ids, keeping those where the team made two or more passes/carries.
- Correlations are Pearson's r; "within match" compares the difference between the two sides in each match.

## Limitations
- Tournament football is a small sample: three to seven matches per team, so team rankings are noisy and
  strongly shaped by the opponents each team drew.
- Box entries count as progressive and many shots follow a box entry, so finding 2 partly measures the same
  thing twice. Looking only at the 16,701 possessions with no box entry, those with a progressive action still
  ended in a shot 13.5% of the time against 2.8% without, so the effect is real but smaller than the headline gap.
- Correlation isn't cause: better teams both progress more and create more. Game state matters too (a team
  chasing a game progresses and shoots more).
- Carries and their end points come from StatsBomb's event data, which records carries between events rather
  than full tracking. Minutes are approximate around half-time and stoppage time.

## How to run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./run_pipeline.sh          # download (about 30 seconds), clean, analyse: charts/ and data/processed/
streamlit run app/streamlit_app.py
```
Raw data is not stored in the repo (`data/raw/` is git-ignored); `src/download.py` fetches it again.

| File | What it does |
|---|---|
| `src/download.py` | Downloads events and lineups for the three tournaments and keeps only passes, carries and shots |
| `src/clean.py` | Flags progressive actions, box and final-third entries; builds minutes played per player |
| `src/analysis.py` | Team, possession and player analysis; writes the charts and `data/processed/key_findings.json` |
| `app/streamlit_app.py` | Interactive player and team explorer with progressive-action pitch maps |

## Data source and licence
Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data), provided free by StatsBomb (Hudl) for
non-commercial use. This project is for learning and portfolio purposes and credits StatsBomb as required.

![StatsBomb](https://raw.githubusercontent.com/statsbomb/open-data/master/img/SB%20-%20Icon%20Lockup%20-%20Colour%20positive.png)
