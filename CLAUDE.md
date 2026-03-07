# RBCC Golf Tournament – Project Context

## What This Is
Interactive data dashboard for the **RBCC 15 & Under – Feb 2026** two-man best ball golf tournament at Rocky Bayou Country Club, par 72.

Data is scraped from GolfGenius and presented as a self-contained HTML dashboard.

## Live URL
**https://supernole1.github.io/rbcc-golf-tournament/dashboard.html**
Repo: https://github.com/supernole1/rbcc-golf-tournament

## Files
| File | Purpose |
|------|---------|
| `scraper.py` | Fetches all tournament data from GolfGenius, writes `tournament_data.json` |
| `build_dashboard.py` | Reads `tournament_data.json`, generates `dashboard.html` |
| `tournament_data.json` | Full scraped data — 30 teams, 120 player-rounds, hole-by-hole scores |
| `dashboard.html` | The interactive dashboard; open in any browser |
| `player_scores.csv` | Flat CSV of individual player scores (legacy) |
| `team_summary.csv` | Flat CSV of team-level summary (legacy) |

## Workflow
1. **Re-scrape latest data**: `python3 scraper.py`
2. **Rebuild dashboard**: `python3 build_dashboard.py`
3. **Open dashboard**: open `dashboard.html` in browser
4. **Push to GitHub**: `git add dashboard.html tournament_data.json && git commit -m "msg" && git push`

Both scripts must be run from the project directory (`rbcc-golf-tournament/`).

## Tournament Structure
- **Format**: Two-man best ball (net). Each hole counts the better net score of the two players.
- **Players per team**: A player (lower handicap, listed first) + B player (higher handicap)
- **Rounds**: R1 = Saturday Feb 28 · R2 = Sunday Mar 1 · **Tournament complete**
- **Field**: 30 teams (60 players)
- **Course pars**: H1-9: 4,4,5,3,4,4,5,3,4 (36) | H10-18: 4,4,3,5,4,3,4,5,4 (36) = 72

## GolfGenius Data Sources
- **Tournament page**: https://rbcc-15underfeb2026.golfgenius.com/pages/12417793050175097157
- **Widget (iframe)**: `/leagues/12417792908441176358/widgets/tournament_results?shared=false`
- **Standings**: `/v2tournaments/12417793258984327640?player_stats_for_portal=true&round_index=2`
- **Team detail**: `/tournaments2/details/{aggregate_id}` — one page per team, contains both rounds

### Scraping Notes
- The main page uses an iframe; data is NOT on the outer page
- GolfGenius requires a spoofed Chrome User-Agent (curl works; Playwright needed only for interactive exploration)
- All tournament data endpoints return full HTML pages (not JSON)
- The detail page has ONE `<table class='detail_table'>` with both rounds; sections split by `<tr class='header_row'>` containing a `<strong>` date
- Player rows: `<tr class='net-line'>` — handicap shown as `(N)` or `(+N)` in the link text
- Plus handicaps (e.g. `+1`) stored as negative integers (e.g. `-1`); `net = gross - handicap` so `net = gross - (-1) = gross + 1`
- Handicap strokes per hole indicated by `●` in `<div class='handicap-dots'>`
- Team net score per hole: row containing "Net Score" text
- To-par per hole: row containing "To Par" text

## Data Schema (tournament_data.json)
```json
{
  "tournament": "RBCC 15 & Under - Feb 2026",
  "course": "RBCC (GOLD - Men)",
  "course_pars": [4,4,5,3,4,4,5,3,4, 4,4,3,5,4,3,4,5,4],
  "course_par_total": 72,
  "teams": [
    {
      "pos": "T1",
      "team_name": "J. Radgowski + T. Cartwright",
      "aggregate_id": "12493402023250643207",
      "to_par": "-16",
      "R1": "64", "R2": "64",
      "total_net": "128",
      "rounds": {
        "R1": {
          "date": "Sat, February 28",
          "completed": true,
          "players": [
            {
              "role": "A", "round": "R1",
              "name": "Radgowski, J",
              "handicap": 4,
              "holes_gross": [4,5,5,3,6,4,5,3,4, 4,5,3,5,4,4,5,5,5],
              "holes_net":  [4,5,5,3,5,4,5,3,3, 4,5,3,5,3,4,4,4,5],
              "handicap_strokes": [0,0,0,0,1,0,0,0,1, 0,0,0,0,1,0,1,0,0],
              "front9": 39, "back9": 40, "gross": 79, "net": 75
            },
            { "role": "B", "round": "R1", ... }
          ],
          "team_net_per_hole": [3,4,5,2,5,3,4,3,3, 2,4,3,5,3,3,4,4,4],
          "to_par_per_hole": [-1,0,0,-1,1,-1,-1,0,-1, -2,0,0,0,-1,0,0,-1,0]
        },
        "R2": { "completed": true, ... }
      }
    }
  ]
}
```

## Dashboard Tabs
1. **Standings** — Sortable team standings (R1/R2/Total net) with A/B player detail per round; score distribution charts
2. **Player Stats** — All 60 players ranked by 36-total gross; R1/R2/36-total columns; "vs expected" differential
3. **A vs B Group** — A player group vs B player group comparison charts
4. **Hole Analysis** — R1, R2, and Combined scorecards; avg gross/net to-par per hole; scoring distribution charts
5. **Partner Analysis** — Per team: how many holes each player contributed the better net score across both rounds
6. **Handicap Analysis** — HC vs gross scatter (A and B separately); front vs back 9; best/worst vs handicap tables

## Key build_dashboard.py Patterns
- `HTML = f"""..."""` starts at the top; subsequent blocks use `HTML += f"""..."""` or `HTML += """..."""`
  - **All JS-heavy blocks must use `HTML += f"""..."""`** (not plain `"""`) or `{{`/`}}` won't escape correctly
- `players` list = all completed-round player records (120 total = 2 rounds × 30 teams × 2 players); each tagged with `"round": label`
- `players_agg` = one record per unique player (30 A + 30 B) with `r1_gross`, `r2_gross`, `total_gross`, `diff`
- `a_players` / `b_players` = all player records (both rounds) filtered by role
- `a_agg` / `b_agg` = unique players filtered by role (use for HC distribution etc.)
- `r1_players_rnd` / `r2_players_rnd` = player records for each specific round
- `round_hole_stats(rnd_label)` → `(avg_gross, avg_net, scoring_dist, team_avg, players_rnd)` per hole
- `team_gross_per_hole(rnd_label=None)` → avg best-ball gross (min A/B) per hole
- `fmt_hc(hc)` → "+1" for -1, "4" for 4, "?" for None
- `hc_sort(hc_str)` → numeric sort key for DataTables `data-order` ("+1"→-1, "?"→99)
- `to_par_sort(s)` → numeric sort key ("E"→0, "-8"→-8, "—"→999)
- `make_scorecard(heading, ...)` → builds full scorecard table HTML
- DataTables initialized on `standingsTable` (order col 4), `playersTable` (order col 6), `contribTable` (order col 0)
- Plus handicap players: Braswell T, Smith J, Olson J all have `handicap: -1`

## Key Statistics (Final / Both Rounds)
- Tournament champion: 4 teams tied at overall leaders (see standings)
- R1 leaders: 4 teams at -8 (64) — Radgowski/Cartwright, Mathers/Harrington, Poate/Robbins, Rogers/Comparin
- R1 best individual gross: B. Mathers — 67 (scratch)
- Partner contribution (36 holes): nearly equal — A and B contribute similar number of holes

## Potential Future Enhancements
- Hole-by-hole scorecard view per team
- "Money holes" analysis (which holes separate the leaderboard)
- Score vs handicap regression line on scatter charts
- Export to PDF / print-friendly view
