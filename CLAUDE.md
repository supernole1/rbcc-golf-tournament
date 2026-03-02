# RBCC Golf Tournament – Project Context

## What This Is
Interactive data dashboard for the **RBCC 15 & Under – Feb 2026** two-man best ball golf tournament at Rocky Bayou Country Club (GOLD – Men tees), par 72.

Data is scraped from GolfGenius and presented as a self-contained HTML dashboard.

## Files
| File | Purpose |
|------|---------|
| `scraper.py` | Fetches all tournament data from GolfGenius, writes `tournament_data.json` |
| `build_dashboard.py` | Reads `tournament_data.json`, generates `dashboard.html` |
| `tournament_data.json` | Full scraped data — 30 teams, 60 players, hole-by-hole scores |
| `dashboard.html` | The interactive dashboard; open in any browser |
| `player_scores.csv` | Flat CSV of individual player scores (legacy, from earlier scraper version) |
| `team_summary.csv` | Flat CSV of team-level summary (legacy) |

## Workflow
1. **Re-scrape latest data**: `python3 scraper.py`
2. **Rebuild dashboard**: `python3 build_dashboard.py`
3. **Open dashboard**: open `dashboard.html` in browser

Both scripts must be run from the project directory (`rbcc-golf-tournament/`).

## Tournament Structure
- **Format**: Two-man best ball (net). Each hole counts the better net score of the two players.
- **Players per team**: A player (lower handicap, listed first) + B player (higher handicap)
- **Rounds**: R1 = Saturday Feb 28 · R2 = Sunday Mar 1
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
- Player rows: `<tr class='net-line'>` — handicap shown as `(N)` in the link text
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
      "to_par": "-8",
      "R1": "64",
      "R2": "",
      "total_net": "64",
      "rounds": {
        "R1": {
          "date": "Sat, February 28",
          "completed": true,
          "players": [
            {
              "role": "A",
              "name": "Radgowski, J",
              "handicap": 4,
              "holes_gross": [4,5,5,3,6,4,5,3,4, 4,5,3,5,4,4,5,5,5],
              "holes_net": [4,5,5,3,5,4,5,3,3, 4,5,3,5,3,4,4,4,5],
              "handicap_strokes": [0,0,0,0,1,0,0,0,1, 0,0,0,0,1,0,1,0,0],
              "front9": 39, "back9": 40, "gross": 79, "net": 75
            },
            { "role": "B", ... }
          ],
          "team_net_per_hole": [3,4,5,2,5,3,4,3,3, 2,4,3,5,3,3,4,4,4],
          "to_par_per_hole": [-1,0,0,-1,1,-1,-1,0,-1, -2,0,0,0,-1,0,0,-1,0]
        },
        "R2_inprog": { "completed": false, ... }
      }
    }
  ]
}
```

## Dashboard Tabs
1. **Standings** — Sortable team standings with A/B player detail; score distribution charts
2. **Player Stats** — All 60 players ranked by gross; A vs B comparison charts; "vs expected" differential
3. **Hole Analysis** — Avg gross & team net vs par per hole; stacked scoring distribution (eagle/birdie/par/bogey/double+)
4. **Partner Analysis** — Per team: how many holes each player contributed the better net score
5. **Handicap Analysis** — HC vs gross scatter (A and B separately); front vs back 9; best/worst vs handicap tables

## Key Statistics (R1 Snapshot)
- Leaders: 4 teams at -8 (64) — Radgowski/Cartwright, Mathers/Harrington, Poate/Robbins, Rogers/Comparin
- Best individual gross: B. Mathers — 67 (5 under par, scratch)
- A player avg: 79.3 gross, 4.7 HC avg
- B player avg: 86.9 gross, 12.0 HC avg
- Partner contribution: A wins 5.3 holes/team, B wins 5.6, 7.1 ties (nearly equal contribution)
- Easiest holes (team net): H9 (-0.73 vs par), H6 (-0.43), H3 (-0.47)
- Hardest holes (team net): H8 (+0.23), H12 (+0.27), H17 (+0.03), H18 (+0.20)

## Potential Future Enhancements
- R2 data integration once round completes (scraper already handles it)
- 36-hole combined standings view
- Hole-by-hole scorecard view per team
- Best ball contribution analysis per hole across the field
- "Money holes" analysis (which holes separate the leaderboard)
- Score vs handicap regression line on scatter charts
- Export to PDF / print-friendly view
- Auto-refresh when tournament is in progress
