"""
Build interactive HTML dashboard for RBCC 15 & Under Feb 2026 Tournament
"""

import json
import statistics
from collections import defaultdict

with open("tournament_data.json") as f:
    data = json.load(f)

teams = data["teams"]
course_pars = data["course_pars"]
par_total = data["course_par_total"]
hole_nums = list(range(1, 19))
FRONT9_PAR = sum(course_pars[:9])
BACK9_PAR = sum(course_pars[9:])

# ─── Extract all player records from all completed rounds ─────────────────────
players = []
for t in teams:
    for label, r in t["rounds"].items():
        if not r["completed"]:
            continue
        for p in r["players"]:
            if p.get("has_scores"):
                hc = p["handicap"]
                gross = p["gross"]
                net = p["net"] if hc is not None else None
                players.append({
                    "team": t["team_name"],
                    "pos": t["pos"],
                    "role": p["role"],
                    "name": p["name"],
                    "handicap": hc,
                    "gross": gross,
                    "net": net,
                    "holes_gross": p["holes_gross"],
                    "holes_net": p.get("holes_net", []),
                    "strokes": p.get("handicap_strokes", []),
                    "front9": p["front9"],
                    "back9": p["back9"],
                    "round": label,
                })

a_players = [p for p in players if p["role"] == "A"]
b_players = [p for p in players if p["role"] == "B"]

# ─── Hole stats across all players ───────────────────────────────────────────
hole_avg_gross = []
hole_avg_net = []
hole_scoring_dist = []  # per hole: {eagle, birdie, par, bogey, double+}

for h in range(18):
    par = course_pars[h]
    gross_scores = [p["holes_gross"][h] for p in players if len(p["holes_gross"]) == 18]
    net_scores = [p["holes_net"][h] for p in players if len(p["holes_net"]) == 18]
    hole_avg_gross.append(round(statistics.mean(gross_scores), 2) if gross_scores else 0)
    hole_avg_net.append(round(statistics.mean(net_scores), 2) if net_scores else 0)

    dist = {"eagle_or_better": 0, "birdie": 0, "par": 0, "bogey": 0, "double_plus": 0}
    for s in gross_scores:
        diff = s - par
        if diff <= -2:
            dist["eagle_or_better"] += 1
        elif diff == -1:
            dist["birdie"] += 1
        elif diff == 0:
            dist["par"] += 1
        elif diff == 1:
            dist["bogey"] += 1
        else:
            dist["double_plus"] += 1
    hole_scoring_dist.append(dist)

# ─── Team net per hole stats (all completed rounds) ───────────────────────────
team_net_per_hole = []  # per hole: list of team net scores across all rounds
for h in range(18):
    scores = []
    for t in teams:
        for label, r in t["rounds"].items():
            if r["completed"] and len(r["team_net_per_hole"]) == 18:
                scores.append(r["team_net_per_hole"][h])
                # No break — collect both R1 and R2
    team_net_per_hole.append(scores)

team_hole_avg = [round(statistics.mean(s), 2) if s else 0 for s in team_net_per_hole]
team_hole_to_par = [round(statistics.mean(s) - course_pars[h], 2) for h, s in enumerate(team_net_per_hole) if s]

# ─── Per-round hole stats (R1 and R2 separately) ─────────────────────────────
def round_hole_stats(rnd_label):
    """Compute per-hole avg gross, avg net, scoring dist, and team net avg for one round."""
    rplayers = [p for p in players if p["round"] == rnd_label]
    avg_g, avg_n, sdist = [], [], []
    for h in range(18):
        par = course_pars[h]
        gs = [p["holes_gross"][h] for p in rplayers if len(p["holes_gross"]) == 18]
        ns = [p["holes_net"][h]   for p in rplayers if len(p["holes_net"])   == 18]
        avg_g.append(round(statistics.mean(gs), 2) if gs else 0)
        avg_n.append(round(statistics.mean(ns), 2) if ns else 0)
        dist = {"eagle_or_better": 0, "birdie": 0, "par": 0, "bogey": 0, "double_plus": 0}
        for s in gs:
            d = s - par
            if d <= -2: dist["eagle_or_better"] += 1
            elif d == -1: dist["birdie"] += 1
            elif d == 0:  dist["par"] += 1
            elif d == 1:  dist["bogey"] += 1
            else:         dist["double_plus"] += 1
        sdist.append(dist)
    team_avgs = []
    for h in range(18):
        sc = [r["team_net_per_hole"][h]
              for t in teams for label, r in t["rounds"].items()
              if label == rnd_label and r["completed"] and len(r["team_net_per_hole"]) == 18]
        team_avgs.append(round(statistics.mean(sc), 2) if sc else 0)
    return avg_g, avg_n, sdist, team_avgs, rplayers

r1_hole_avg_gross, r1_hole_avg_net, r1_hole_scoring_dist, r1_team_hole_avg, r1_players_rnd = round_hole_stats("R1")
r2_hole_avg_gross, r2_hole_avg_net, r2_hole_scoring_dist, r2_team_hole_avg, r2_players_rnd = round_hole_stats("R2")

# Fix length
team_hole_to_par = [round(statistics.mean(s) - course_pars[h], 2) if s else 0 for h, s in enumerate(team_net_per_hole)]

# ─── Team best-ball GROSS per hole (lower of A/B gross each hole) ─────────────
def team_gross_per_hole(rnd_label=None):
    """Average best-ball gross per hole (min of A gross, B gross) across all teams/rounds."""
    per_hole = [[] for _ in range(18)]
    for t in teams:
        for label, r in t["rounds"].items():
            if rnd_label and label != rnd_label:
                continue
            if not r["completed"] or len(r["players"]) < 2:
                continue
            pa = next((p for p in r["players"] if p["role"] == "A"), None)
            pb = next((p for p in r["players"] if p["role"] == "B"), None)
            if not pa or not pb or len(pa.get("holes_gross", [])) != 18 or len(pb.get("holes_gross", [])) != 18:
                continue
            for h in range(18):
                per_hole[h].append(min(pa["holes_gross"][h], pb["holes_gross"][h]))
    return [round(statistics.mean(s), 2) if s else 0 for s in per_hole]

team_gross_hole_avg    = team_gross_per_hole()
r1_team_gross_hole_avg = team_gross_per_hole("R1")
r2_team_gross_hole_avg = team_gross_per_hole("R2")

# ─── Team contribution (who had the better net per hole, all rounds) ──────────
a_contrib = []  # per team: combined across all completed rounds

for t in teams:
    total_a = total_b = total_ties = 0
    rounds_counted = 0
    for label, r in t["rounds"].items():
        if not r["completed"] or len(r["players"]) < 2:
            continue
        pa = next((p for p in r["players"] if p["role"] == "A"), None)
        pb = next((p for p in r["players"] if p["role"] == "B"), None)
        if not pa or not pb or len(pa.get("holes_net", [])) != 18 or len(pb.get("holes_net", [])) != 18:
            continue
        a_wins = sum(1 for a, b in zip(pa["holes_net"], pb["holes_net"]) if a < b)
        b_wins = sum(1 for a, b in zip(pa["holes_net"], pb["holes_net"]) if b < a)
        ties = 18 - a_wins - b_wins
        total_a += a_wins
        total_b += b_wins
        total_ties += ties
        rounds_counted += 1
    if rounds_counted > 0:
        a_contrib.append({"team": t["team_name"], "a": total_a, "b": total_b, "ties": total_ties,
                          "total_holes": rounds_counted * 18})

# ─── Handicap vs score analysis (both rounds, two points per player) ──────────
hc_vs_gross_a = [(p["handicap"], p["gross"]) for p in a_players if p["handicap"] is not None]
hc_vs_gross_b = [(p["handicap"], p["gross"]) for p in b_players if p["handicap"] is not None]

# ─── Score differential (gross - expected) ───────────────────────────────────
# ─── Handicap display helper ──────────────────────────────────────────────────
def fmt_hc(hc):
    """Display handicap: negative values (plus handicaps) shown as +1, +2 etc."""
    if hc is None:
        return "?"
    if hc < 0:
        return f"+{abs(hc)}"
    return str(hc)

# Expected gross = par + handicap; positive = worse than expected
def score_diff(p):
    if p["handicap"] is None or p["gross"] is None:
        return None
    return p["gross"] - (par_total + p["handicap"])

# ─── A vs B Group Analysis data ───────────────────────────────────────────────
def group_stats(group):
    gross = [p["gross"] for p in group if p["gross"]]
    nets  = [p["net"]   for p in group if p["net"]]
    hcs   = [p["handicap"] for p in group if p["handicap"] is not None]
    diffs = [score_diff(p) for p in group if score_diff(p) is not None]
    f9    = [p["front9"] for p in group if p["front9"]]
    b9    = [p["back9"]  for p in group if p["back9"]]
    return {
        "count":      len(gross),
        "avg_gross":  round(statistics.mean(gross), 1)  if gross else 0,
        "med_gross":  round(statistics.median(gross), 1) if gross else 0,
        "std_gross":  round(statistics.stdev(gross), 1)  if len(gross) > 1 else 0,
        "best_gross": min(gross) if gross else 0,
        "worst_gross":max(gross) if gross else 0,
        "avg_net":    round(statistics.mean(nets), 1)   if nets else 0,
        "avg_hc":     round(statistics.mean(hcs), 1)    if hcs else 0,
        "avg_diff":   round(statistics.mean(diffs), 1)  if diffs else 0,
        "med_diff":   round(statistics.median(diffs), 1) if diffs else 0,
        "avg_f9":     round(statistics.mean(f9), 1)     if f9 else 0,
        "avg_b9":     round(statistics.mean(b9), 1)     if b9 else 0,
        "pct_at_or_better": round(sum(1 for d in diffs if d <= 0) / len(diffs) * 100) if diffs else 0,
    }

stats_a = group_stats(a_players)
stats_b = group_stats(b_players)

# Per-hole average gross by group
def hole_avgs(group):
    return [
        round(statistics.mean(p["holes_gross"][h] for p in group if len(p["holes_gross"]) == 18), 2)
        for h in range(18)
    ]

a_hole_avg_gross = hole_avgs(a_players)
b_hole_avg_gross = hole_avgs(b_players)

# Scoring category counts by group (gross vs par)
def scoring_cats(group):
    cats = {"eagle_or_better": 0, "birdie": 0, "par": 0, "bogey": 0, "double_plus": 0}
    total = 0
    for p in group:
        if len(p["holes_gross"]) != 18:
            continue
        for h, s in enumerate(p["holes_gross"]):
            diff = s - course_pars[h]
            total += 1
            if   diff <= -2: cats["eagle_or_better"] += 1
            elif diff == -1: cats["birdie"] += 1
            elif diff ==  0: cats["par"] += 1
            elif diff ==  1: cats["bogey"] += 1
            else:            cats["double_plus"] += 1
    # convert to percentages
    return {k: round(v / total * 100, 1) if total else 0 for k, v in cats.items()}

a_cats = scoring_cats(a_players)
b_cats = scoring_cats(b_players)

# Differential histogram buckets for A and B
def diff_buckets(group):
    buckets = {}
    for p in group:
        d = score_diff(p)
        if d is None:
            continue
        buckets[d] = buckets.get(d, 0) + 1
    return buckets

a_diff_bkts = diff_buckets(a_players)
b_diff_bkts = diff_buckets(b_players)
all_diff_keys = sorted(set(list(a_diff_bkts) + list(b_diff_bkts)))

# Gross score histogram (overlapping) - 5-shot buckets
def gross_buckets(group):
    bkts = {}
    for p in group:
        if p["gross"]:
            b = (p["gross"] // 5) * 5
            bkts[b] = bkts.get(b, 0) + 1
    return bkts

a_gbkts = gross_buckets(a_players)
b_gbkts = gross_buckets(b_players)
all_gross_keys = sorted(set(list(a_gbkts) + list(b_gbkts)))

# ─── Aggregate per player across both rounds ──────────────────────────────────
_pdict = {}
for p in players:
    key = (p["name"], p["team"])
    if key not in _pdict:
        _pdict[key] = {"name": p["name"], "team": p["team"], "pos": p["pos"],
                       "role": p["role"], "handicap": p["handicap"], "rounds": {}}
    _pdict[key]["rounds"][p["round"]] = p

players_agg = []
for (name, team), pd in _pdict.items():
    rnds = pd["rounds"]
    r1 = rnds.get("R1", {})
    r2 = rnds.get("R2", {})
    r1g = r1.get("gross")
    r2g = r2.get("gross")
    r1n = r1.get("net")
    r2n = r2.get("net")
    hc = pd["handicap"]
    total_g = ((r1g or 0) + (r2g or 0)) if (r1g is not None and r2g is not None) else (r1g or r2g)
    total_n = ((r1n or 0) + (r2n or 0)) if (r1n is not None and r2n is not None) else (r1n or r2n)
    rounds_played = sum(1 for g in [r1g, r2g] if g is not None)
    diff = (total_g - rounds_played * (par_total + (hc or 0))) if total_g is not None and hc is not None else None
    players_agg.append({
        "name": name, "team": team, "pos": pd["pos"], "role": pd["role"],
        "handicap": hc, "r1_gross": r1g, "r2_gross": r2g,
        "total_gross": total_g, "total_net": total_n,
        "diff": diff, "rounds_played": rounds_played,
    })
players_agg.sort(key=lambda x: (x["total_gross"] or 9999))

# Unique A/B player lists (one entry per player, not per round)
a_agg = [p for p in players_agg if p["role"] == "A"]
b_agg = [p for p in players_agg if p["role"] == "B"]

players_with_diff = sorted(
    [(p, p["diff"]) for p in players_agg if p["diff"] is not None],
    key=lambda x: x[1]
)

# ─── Generate JSON for charts ─────────────────────────────────────────────────
def js(obj):
    return json.dumps(obj)

standings_rows = []
for t in teams:
    # Collect players indexed by round and role
    by_round = {}
    for label, r in t["rounds"].items():
        if r["completed"]:
            by_round[label] = {p["role"]: p for p in r["players"]}

    def _p(rnd, role, field, default=""):
        return by_round.get(rnd, {}).get(role, {}).get(field, default) or default

    # Use R1 for name/HC; fall back to R2 if R1 missing
    a_ref = by_round.get("R1", by_round.get("R2", {})).get("A", {})
    b_ref = by_round.get("R1", by_round.get("R2", {})).get("B", {})

    standings_rows.append({
        "pos":    t["pos"],
        "team":   t["team_name"],
        "to_par": t["to_par"],
        "R1":     t["R1"],
        "R2":     t["R2"],
        "total":  t["total_net"],
        "a_name":     a_ref.get("name", ""),
        "a_hc":       fmt_hc(a_ref.get("handicap")),
        "a_r1_gross": _p("R1", "A", "gross"),
        "a_r1_net":   _p("R1", "A", "net"),
        "a_r2_gross": _p("R2", "A", "gross"),
        "a_r2_net":   _p("R2", "A", "net"),
        "b_name":     b_ref.get("name", ""),
        "b_hc":       fmt_hc(b_ref.get("handicap")),
        "b_r1_gross": _p("R1", "B", "gross"),
        "b_r1_net":   _p("R1", "B", "net"),
        "b_r2_gross": _p("R2", "B", "gross"),
        "b_r2_net":   _p("R2", "B", "net"),
    })

players_rows = players_agg  # already sorted by 36-hole total gross

# ─── Stat card pre-computations ───────────────────────────────────────────────
_r1_sorted = sorted([(t, int(t['R1'])) for t in teams if t['R1']], key=lambda x: x[1])
_r2_sorted = sorted([(t, int(t['R2'])) for t in teams if t['R2']], key=lambda x: x[1])
r1_leader_team = _r1_sorted[0][0] if _r1_sorted else None
r2_leader_team = _r2_sorted[0][0] if _r2_sorted else None
r1_leader_topar = f"{int(r1_leader_team['R1']) - par_total:+d}" if r1_leader_team else "—"
r2_leader_topar = f"{int(r2_leader_team['R2']) - par_total:+d}" if r2_leader_team else "—"

r1_valid = [p for p in r1_players_rnd if p['gross']]
r2_valid = [p for p in r2_players_rnd if p['gross']]
r1_min_gross = min(p['gross'] for p in r1_valid) if r1_valid else None
r2_min_gross = min(p['gross'] for p in r2_valid) if r2_valid else None
r1_best_name = next(p['name'] for p in r1_valid if p['gross'] == r1_min_gross) if r1_min_gross else "—"
r2_best_name = next(p['name'] for p in r2_valid if p['gross'] == r2_min_gross) if r2_min_gross else "—"

r1_a_rnd = [p for p in r1_valid if p['role'] == 'A']
r1_b_rnd = [p for p in r1_valid if p['role'] == 'B']
r2_a_rnd = [p for p in r2_valid if p['role'] == 'A']
r2_b_rnd = [p for p in r2_valid if p['role'] == 'B']
r1_avg = statistics.mean(p['gross'] for p in r1_valid) if r1_valid else 0
r2_avg = statistics.mean(p['gross'] for p in r2_valid) if r2_valid else 0
r1_a_avg = statistics.mean(p['gross'] for p in r1_a_rnd) if r1_a_rnd else 0
r1_b_avg = statistics.mean(p['gross'] for p in r1_b_rnd) if r1_b_rnd else 0
r2_a_avg = statistics.mean(p['gross'] for p in r2_a_rnd) if r2_a_rnd else 0
r2_b_avg = statistics.mean(p['gross'] for p in r2_b_rnd) if r2_b_rnd else 0

HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RBCC 15 &amp; Under – Feb 2026 Tournament</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<link href="https://cdn.datatables.net/1.13.8/css/dataTables.bootstrap5.min.css" rel="stylesheet">
<link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css" rel="stylesheet">
<style>
  :root {{
    --green: #1a5c2a;
    --light-green: #2d8c4e;
    --gold: #c8a951;
    --bg: #f5f8f5;
  }}
  body {{ background: var(--bg); font-family: 'Segoe UI', sans-serif; }}
  .hero {{
    background: linear-gradient(135deg, var(--green) 0%, var(--light-green) 100%);
    color: #fff;
    padding: 2.5rem 2rem 2rem;
    margin-bottom: 1.5rem;
  }}
  .hero h1 {{ font-size: 2rem; font-weight: 700; margin: 0; }}
  .hero .subtitle {{ color: rgba(255,255,255,.8); margin-top: .25rem; }}
  .stat-card {{
    background: #fff;
    border-radius: 12px;
    padding: 1.25rem 1.5rem;
    box-shadow: 0 2px 8px rgba(0,0,0,.08);
    margin-bottom: 1rem;
    border-left: 4px solid var(--green);
  }}
  .stat-card .label {{ color: #666; font-size: .8rem; text-transform: uppercase; letter-spacing: .05em; }}
  .stat-card .value {{ font-size: 1.8rem; font-weight: 700; color: var(--green); }}
  .stat-card .sub {{ font-size: .85rem; color: #555; }}
  .section-card {{
    background: #fff;
    border-radius: 12px;
    padding: 1.5rem;
    box-shadow: 0 2px 8px rgba(0,0,0,.08);
    margin-bottom: 1.5rem;
  }}
  .section-card h2 {{
    font-size: 1.25rem;
    font-weight: 600;
    color: var(--green);
    border-bottom: 2px solid var(--gold);
    padding-bottom: .5rem;
    margin-bottom: 1rem;
  }}
  .pos-badge {{
    background: var(--green); color: #fff;
    border-radius: 6px; padding: 2px 8px;
    font-size: .8rem; font-weight: 600;
  }}
  .score-red {{ color: #c0392b; font-weight: 600; }}
  .score-green {{ color: #1a5c2a; font-weight: 600; }}
  .score-black {{ color: #333; }}
  .player-sub {{ font-size: .82rem; color: #555; padding-left: 1.5rem; }}
  .nav-tabs .nav-link.active {{ background: var(--green); color: #fff; border-color: var(--green); }}
  .nav-tabs .nav-link {{ color: var(--green); }}
  .table-sm td, .table-sm th {{ padding: .35rem .6rem; }}
  .role-a {{ background: #e8f4e8; }}
  .role-b {{ background: #f0f0ff; }}
  canvas {{ max-height: 350px; }}
  .hole-par {{ font-size: .7rem; color: #888; }}
  .contrib-bar {{ height: 20px; border-radius: 4px; }}
  .badge-a {{ background: #1a5c2a; color: #fff; }}
  .badge-b {{ background: #2c3e8c; color: #fff; }}
</style>
</head>
<body>

<div class="hero">
  <div class="container-fluid">
    <h1><i class="bi bi-flag-fill me-2" style="color:var(--gold)"></i>RBCC 15 &amp; Under – Feb 2026</h1>
    <div class="subtitle">Two-Man Best Ball Net · Rocky Bayou Country Club · Par {par_total}</div>
    <div class="subtitle mt-1">Round 1: Saturday Feb 28 · Round 2: Sunday Mar 1 · Tournament Complete</div>
  </div>
</div>

<div class="container-fluid px-4">

<!-- ── STAT CARDS ── -->
<div class="row g-3 mb-1">
  <div class="col-12"><span class="badge bg-secondary" style="font-size:.8rem;letter-spacing:.06em;">ROUND 1 &nbsp;·&nbsp; SAT FEB 28</span></div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">R1 Team Leader</div>
      <div class="value score-red">{r1_leader_topar}</div>
      <div class="sub">{r1_leader_team['R1'] if r1_leader_team else '—'} net · {r1_leader_team['team_name'][:25] if r1_leader_team else '—'}</div>
    </div>
  </div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">Lowest Individual Gross</div>
      <div class="value">{r1_min_gross or '—'}</div>
      <div class="sub">{r1_best_name}</div>
    </div>
  </div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">Field Avg Gross</div>
      <div class="value">{r1_avg:.1f}</div>
      <div class="sub">A: {r1_a_avg:.1f} · B: {r1_b_avg:.1f}</div>
    </div>
  </div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">Teams</div>
      <div class="value">{len(teams)}</div>
      <div class="sub">{len(teams)*2} players competing</div>
    </div>
  </div>
</div>
<div class="row g-3 mb-3">
  <div class="col-12"><span class="badge bg-secondary" style="font-size:.8rem;letter-spacing:.06em;">ROUND 2 &nbsp;·&nbsp; SUN MAR 1</span></div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">R2 Team Leader</div>
      <div class="value score-red">{r2_leader_topar}</div>
      <div class="sub">{r2_leader_team['R2'] if r2_leader_team else '—'} net · {r2_leader_team['team_name'][:25] if r2_leader_team else '—'}</div>
    </div>
  </div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">Lowest Individual Gross</div>
      <div class="value">{r2_min_gross or '—'}</div>
      <div class="sub">{r2_best_name}</div>
    </div>
  </div>
  <div class="col-6 col-md-3">
    <div class="stat-card">
      <div class="label">Field Avg Gross</div>
      <div class="value">{r2_avg:.1f}</div>
      <div class="sub">A: {r2_a_avg:.1f} · B: {r2_b_avg:.1f}</div>
    </div>
  </div>
  <div class="col-6 col-md-3">
    <div class="stat-card" style="border-left-color:var(--gold)">
      <div class="label">Tournament Champion</div>
      <div class="value score-red">{teams[0]['to_par']}</div>
      <div class="sub">{teams[0]['total_net']} net · {teams[0]['team_name'][:25]}</div>
    </div>
  </div>
</div>

<!-- ── TABS ── -->
<ul class="nav nav-tabs mb-3" id="mainTabs">
  <li class="nav-item"><a class="nav-link active" data-bs-toggle="tab" href="#tab-standings">Standings</a></li>
  <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-players">Player Stats</a></li>
  <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-avb">A vs B Group</a></li>
  <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-holes">Hole Analysis</a></li>
  <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-contrib">Partner Analysis</a></li>
  <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-hc">Handicap Analysis</a></li>
</ul>

<div class="tab-content">

<!-- ═══ STANDINGS TAB ═══ -->
<div class="tab-pane fade show active" id="tab-standings">
  <div class="section-card">
    <h2><i class="bi bi-trophy me-2"></i>Tournament Standings – R1 + R2</h2>
    <div class="table-responsive">
      <table class="table table-hover table-sm align-middle" id="standingsTable">
        <thead class="table-dark">
          <tr>
            <th>Pos</th><th>Team</th><th>R1 Net</th><th>R2 Net</th><th>Total</th><th>To Par</th>
            <th>A Player</th><th>HC</th>
            <th>R1 Gross</th><th>R1 Net</th><th>R2 Gross</th><th>R2 Net</th>
            <th>B Player</th><th>HC</th>
            <th>R1 Gross</th><th>R1 Net</th><th>R2 Gross</th><th>R2 Net</th>
          </tr>
        </thead>
        <tbody>
"""

def fmt_score(s, par_ref):
    if not s or s == "—":
        return "<span class='text-muted'>—</span>"
    try:
        v = int(s)
        diff = v - par_ref
        cls = "score-red" if diff < 0 else ("score-black" if diff == 0 else "score-green")
        return f"<span class='{cls}'>{s}</span>"
    except:
        return s

def fmt_to_par(s):
    if not s or s == "—":
        return "<span class='text-muted'>—</span>"
    try:
        v = int(s)
        cls = "score-red" if v < 0 else ("score-black" if v == 0 else "score-green")
        return f"<span class='{cls}'>{s}</span>"
    except:
        if s and "-" in str(s) and len(s) > 1:
            return f"<span class='score-red'>{s}</span>"
        return s

def _d(v):
    return v if v != "" else "—"

def hc_sort(hc_str):
    """Numeric sort key for formatted HC string: '+1'→-1, '4'→4, '?'→99."""
    if not hc_str or hc_str == "?": return 99
    if str(hc_str).startswith("+"): return -int(str(hc_str)[1:])
    try: return int(hc_str)
    except: return 99

def to_par_sort(s):
    """Numeric sort key for to-par string: 'E'→0, '-8'→-8, '—'→999."""
    if not s or s == "—": return 999
    if s == "E": return 0
    try: return int(s)
    except: return 999

for row in standings_rows:
    r1 = row["R1"] or "—"
    r2 = row["R2"] or "—"
    tot = row["total"] or "—"

    HTML += f"""
          <tr>
            <td><span class="pos-badge">{row['pos']}</span></td>
            <td class="fw-semibold">{row['team']}</td>
            <td>{fmt_score(r1, par_total)}</td>
            <td>{fmt_score(r2, par_total)}</td>
            <td>{fmt_score(tot, par_total * 2)}</td>
            <td data-order="{to_par_sort(row['to_par'] or '—')}">{fmt_to_par(row['to_par'] or '—')}</td>
            <td class="role-a">{row['a_name']}</td>
            <td class="role-a" data-order="{hc_sort(row['a_hc'])}">{_d(row['a_hc'])}</td>
            <td class="role-a">{_d(row['a_r1_gross'])}</td>
            <td class="role-a">{_d(row['a_r1_net'])}</td>
            <td class="role-a">{_d(row['a_r2_gross'])}</td>
            <td class="role-a">{_d(row['a_r2_net'])}</td>
            <td class="role-b">{row['b_name']}</td>
            <td class="role-b" data-order="{hc_sort(row['b_hc'])}">{_d(row['b_hc'])}</td>
            <td class="role-b">{_d(row['b_r1_gross'])}</td>
            <td class="role-b">{_d(row['b_r1_net'])}</td>
            <td class="role-b">{_d(row['b_r2_gross'])}</td>
            <td class="role-b">{_d(row['b_r2_net'])}</td>
          </tr>
"""

HTML += """
        </tbody>
      </table>
    </div>
    <div class="row mt-3">
      <div class="col-md-6">
        <canvas id="scoreDistChart"></canvas>
      </div>
      <div class="col-md-6">
        <canvas id="positionChart"></canvas>
      </div>
    </div>
  </div>
</div>

<!-- ═══ PLAYER STATS TAB ═══ -->
<div class="tab-pane fade" id="tab-players">
  <div class="section-card">
    <h2><i class="bi bi-person-lines-fill me-2"></i>Individual Player Stats – R1 + R2 Combined</h2>
    <div class="row mb-3">
      <div class="col-md-4">
        <canvas id="grossDistChart"></canvas>
      </div>
      <div class="col-md-4">
        <canvas id="aVsBGrossChart"></canvas>
      </div>
      <div class="col-md-4">
        <canvas id="netDistChart"></canvas>
      </div>
    </div>
    <div class="table-responsive">
      <table class="table table-hover table-sm" id="playersTable">
        <thead class="table-dark">
          <tr>
            <th>Role</th><th>Name</th><th>Team (Pos)</th>
            <th>HC</th><th>R1 Gross</th><th>R2 Gross</th>
            <th>36-Total</th><th>36-Net</th>
            <th>vs Expected*</th>
          </tr>
        </thead>
        <tbody>
"""

for p in players_rows:
    role_cls = "role-a" if p["role"] == "A" else "role-b"
    role_badge = f"<span class='badge badge-{p['role'].lower()}'>{p['role']}</span>"
    hc = fmt_hc(p["handicap"])
    diff = p["diff"]
    diff_str = f"{diff:+d}" if diff is not None else "—"
    diff_cls = "score-red" if diff is not None and diff < 0 else ("score-green" if diff is not None and diff > 0 else "")
    r1g = p["r1_gross"] or "—"
    r2g = p["r2_gross"] or "—"
    tot = p["total_gross"] or "—"
    net = p["total_net"] if p["total_net"] is not None else "—"

    HTML += f"""
          <tr class="{role_cls}">
            <td>{role_badge}</td>
            <td class="fw-semibold">{p['name']}</td>
            <td><small>{p['team'][:30]} ({p['pos']})</small></td>
            <td data-order="{hc_sort(hc)}">{hc}</td>
            <td>{r1g}</td>
            <td>{r2g}</td>
            <td class="fw-bold">{tot}</td>
            <td>{net}</td>
            <td class="{diff_cls}">{diff_str}</td>
          </tr>
"""

HTML += """
        </tbody>
      </table>
    </div>
    <p class="text-muted small mt-2">* vs Expected = Gross – (Par + Handicap). Negative means played better than handicap.</p>
  </div>
</div>

<!-- ═══ A VS B GROUP TAB ═══ -->
<div class="tab-pane fade" id="tab-avb">
  <div class="section-card">
    <h2><i class="bi bi-arrow-left-right me-2"></i>A Player Group vs B Player Group – R1 + R2 Combined</h2>
    <p class="text-muted mb-3">Comparing all 30 A players as a group against all 30 B players as a group across both rounds. A = lower-handicap player (listed first on each team). B = higher-handicap player.</p>

    <!-- Stat comparison cards -->
    <div class="row g-3 mb-4">
"""

def avb_card(label, a_val, b_val, lower_is_better=True, fmt="{}", note=""):
    try:
        a_num = float(str(a_val).replace("+",""))
        b_num = float(str(b_val).replace("+",""))
        if lower_is_better:
            a_cls = "text-success fw-bold" if a_num < b_num else ("text-danger fw-bold" if a_num > b_num else "")
            b_cls = "text-success fw-bold" if b_num < a_num else ("text-danger fw-bold" if b_num > a_num else "")
        else:
            a_cls = "text-success fw-bold" if a_num > b_num else ("text-danger fw-bold" if a_num < b_num else "")
            b_cls = "text-success fw-bold" if b_num > a_num else ("text-danger fw-bold" if b_num < a_num else "")
    except:
        a_cls = b_cls = ""
    return f"""
      <div class="col-6 col-md-3">
        <div class="card h-100 border-0 shadow-sm">
          <div class="card-body p-3">
            <div class="text-muted small text-uppercase fw-semibold mb-2">{label}</div>
            <div class="d-flex justify-content-around align-items-center">
              <div class="text-center">
                <div class="badge badge-a mb-1 px-2 py-1">A Players</div>
                <div class="fs-4 fw-bold {a_cls}">{a_val}</div>
              </div>
              <div class="text-muted fs-5">vs</div>
              <div class="text-center">
                <div class="badge badge-b mb-1 px-2 py-1">B Players</div>
                <div class="fs-4 fw-bold {b_cls}">{b_val}</div>
              </div>
            </div>
            {f'<div class="text-muted small text-center mt-1">{note}</div>' if note else ''}
          </div>
        </div>
      </div>
"""

HTML += avb_card("Avg Gross", stats_a['avg_gross'], stats_b['avg_gross'], lower_is_better=True, note="lower is better")
HTML += avb_card("Avg Net", stats_a['avg_net'], stats_b['avg_net'], lower_is_better=True)
HTML += avb_card("Avg Handicap", stats_a['avg_hc'], stats_b['avg_hc'], lower_is_better=True, note="expected gap")
HTML += avb_card("Avg Differential*", stats_a['avg_diff'], stats_b['avg_diff'], lower_is_better=True, note="vs par+HC")
HTML += avb_card("Best Gross", stats_a['best_gross'], stats_b['best_gross'], lower_is_better=True)
HTML += avb_card("Worst Gross", stats_a['worst_gross'], stats_b['worst_gross'], lower_is_better=True)
HTML += avb_card("Std Dev (Gross)", stats_a['std_gross'], stats_b['std_gross'], lower_is_better=True, note="consistency")
HTML += avb_card("Played ≤ Handicap", f"{stats_a['pct_at_or_better']}%", f"{stats_b['pct_at_or_better']}%", lower_is_better=False, note="% at or better")

HTML += f"""
    </div>

    <!-- Charts row 1: gross dist + net dist -->
    <div class="row mb-4">
      <div class="col-md-6">
        <canvas id="avbGrossDist"></canvas>
      </div>
      <div class="col-md-6">
        <canvas id="avbDiffDist"></canvas>
      </div>
    </div>

    <!-- Charts row 2: scoring categories + front/back -->
    <div class="row mb-4">
      <div class="col-md-6">
        <canvas id="avbScoringCats"></canvas>
      </div>
      <div class="col-md-6">
        <canvas id="avbFrontBack"></canvas>
      </div>
    </div>

    <!-- Charts row 3: hole-by-hole avg gross A vs B vs par -->
    <div class="row mb-4">
      <div class="col-12">
        <canvas id="avbHoleChart" style="max-height:300px"></canvas>
      </div>
    </div>

    <!-- Summary table -->
    <h5 class="mt-2 mb-3" style="color:var(--green)">Summary Statistics</h5>
    <div class="table-responsive">
      <table class="table table-bordered table-sm text-center">
        <thead class="table-dark">
          <tr><th>Metric</th><th><span class="badge badge-a">A Players (30)</span></th><th><span class="badge badge-b">B Players (30)</span></th><th>Difference (A–B)</th></tr>
        </thead>
        <tbody>
"""

def summary_row(label, a_val, b_val, lower_better=True, suffix=""):
    try:
        diff = round(float(str(a_val)) - float(str(b_val)), 1)
        if lower_better:
            diff_cls = "text-success" if diff < 0 else ("text-danger" if diff > 0 else "")
        else:
            diff_cls = "text-success" if diff > 0 else ("text-danger" if diff < 0 else "")
        diff_str = f"{diff:+.1f}{suffix}"
    except:
        diff_cls = ""
        diff_str = "—"
    return f"<tr><td class='text-start fw-semibold'>{label}</td><td>{a_val}{suffix}</td><td>{b_val}{suffix}</td><td class='{diff_cls} fw-bold'>{diff_str}</td></tr>\n"

HTML += summary_row("Avg Gross Score", stats_a['avg_gross'], stats_b['avg_gross'])
HTML += summary_row("Median Gross Score", stats_a['med_gross'], stats_b['med_gross'])
HTML += summary_row("Std Dev (Gross)", stats_a['std_gross'], stats_b['std_gross'])
HTML += summary_row("Best Gross", stats_a['best_gross'], stats_b['best_gross'])
HTML += summary_row("Worst Gross", stats_a['worst_gross'], stats_b['worst_gross'])
HTML += summary_row("Avg Net Score", stats_a['avg_net'], stats_b['avg_net'])
HTML += summary_row("Avg Handicap", stats_a['avg_hc'], stats_b['avg_hc'])
HTML += summary_row("Avg Differential (vs Par+HC)", stats_a['avg_diff'], stats_b['avg_diff'])
HTML += summary_row("Median Differential", stats_a['med_diff'], stats_b['med_diff'])
HTML += summary_row("Avg Front 9 Gross", stats_a['avg_f9'], stats_b['avg_f9'])
HTML += summary_row("Avg Back 9 Gross", stats_a['avg_b9'], stats_b['avg_b9'])
HTML += summary_row("% Played At/Better Than HC", f"{stats_a['pct_at_or_better']}%", f"{stats_b['pct_at_or_better']}%", lower_better=False, suffix="")
HTML += f"<tr><td class='text-start fw-semibold'>Eagle or Better %</td><td>{a_cats['eagle_or_better']}%</td><td>{b_cats['eagle_or_better']}%</td><td class='fw-bold'>—</td></tr>"
HTML += f"<tr><td class='text-start fw-semibold'>Birdie %</td><td>{a_cats['birdie']}%</td><td>{b_cats['birdie']}%</td><td class='fw-bold'>—</td></tr>"
HTML += f"<tr><td class='text-start fw-semibold'>Par %</td><td>{a_cats['par']}%</td><td>{b_cats['par']}%</td><td class='fw-bold'>—</td></tr>"
HTML += f"<tr><td class='text-start fw-semibold'>Bogey %</td><td>{a_cats['bogey']}%</td><td>{b_cats['bogey']}%</td><td class='fw-bold'>—</td></tr>"
HTML += f"<tr><td class='text-start fw-semibold'>Double+ %</td><td>{a_cats['double_plus']}%</td><td>{b_cats['double_plus']}%</td><td class='fw-bold'>—</td></tr>"

HTML += f"""
        </tbody>
      </table>
    </div>
    <p class="text-muted small">* Differential = Gross – (Par {par_total} + Handicap). Negative = played better than handicap.</p>
  </div>
</div>

<!-- ═══ HOLE ANALYSIS TAB ═══ -->
<div class="tab-pane fade" id="tab-holes">
  <div class="section-card">
    <h2><i class="bi bi-bar-chart-line me-2"></i>Hole-by-Hole Analysis</h2>
    <div class="row">
      <div class="col-md-6">
        <canvas id="holeAvgChart"></canvas>
      </div>
      <div class="col-md-6">
        <canvas id="teamHoleChart"></canvas>
      </div>
    </div>
    <div class="row mt-3">
      <div class="col-12">
        <canvas id="scoringDistChart"></canvas>
      </div>
    </div>
"""

# ─── Scorecard helpers ────────────────────────────────────────────────────────
def fmt_topar(val):
    sign = "+" if val >= 0 else ""
    return f"{sign}{val:.2f}"

def hole_row(cells_18, out_val, in_val, total_val, label=""):
    """Emit a <tr> with: label | H1-9 | Out | H10-18 | In | Total."""
    s = f"<tr><td class='fw-bold'>{label}</td>"
    for cell in cells_18[:9]:
        s += cell
    s += f"<td class='fw-semibold'>{out_val}</td>"
    for cell in cells_18[9:]:
        s += cell
    s += f"<td class='fw-semibold'>{in_val}</td><td class='fw-bold'>{total_val}</td></tr>"
    return s

def make_scorecard(heading, avg_gross, avg_net, scoring_dist, team_avg, team_gross_avg, n_players):
    fp, bp = FRONT9_PAR, BACK9_PAR
    s = f'<h5 class="mt-4 mb-2" style="color:var(--green)">{heading}</h5>'
    s += '<div class="table-responsive"><table class="table table-sm table-bordered text-center"><thead class="table-dark"><tr><th>Hole</th>'
    for h in hole_nums[:9]: s += f"<th>{h}</th>"
    s += "<th>Out</th>"
    for h in hole_nums[9:]: s += f"<th>{h}</th>"
    s += "<th>In</th><th>Total</th></tr></thead><tbody>"

    # Par
    par_cells = [f"<td>{course_pars[h]}</td>" for h in range(18)]
    s += hole_row(par_cells, fp, bp, par_total, "Par")

    # Avg player gross to-par
    gc = []
    for h in range(18):
        diff = round(avg_gross[h] - course_pars[h], 2)
        cls = "text-success fw-bold" if diff < 0 else ("text-danger fw-bold" if diff > 0.5 else "")
        gc.append(f"<td class='{cls}'>{fmt_topar(diff)}</td>")
    f9g = round(sum(avg_gross[:9]) - fp, 2)
    b9g = round(sum(avg_gross[9:]) - bp, 2)
    s += hole_row(gc, fmt_topar(f9g), fmt_topar(b9g), fmt_topar(round(f9g+b9g, 2)), "Avg Player Gross To-Par")

    # Avg team best-ball gross to-par
    tgc = []
    for h in range(18):
        diff = round(team_gross_avg[h] - course_pars[h], 2)
        cls = "text-success fw-bold" if diff < 0 else ("text-danger fw-bold" if diff > 0.5 else "")
        tgc.append(f"<td class='{cls}'>{fmt_topar(diff)}</td>")
    f9tg = round(sum(team_gross_avg[:9]) - fp, 2)
    b9tg = round(sum(team_gross_avg[9:]) - bp, 2)
    s += hole_row(tgc, fmt_topar(f9tg), fmt_topar(b9tg), fmt_topar(round(f9tg+b9tg, 2)), "Avg Team Gross To-Par")

    # Avg player net to-par
    nc = []
    for h in range(18):
        diff = round(avg_net[h] - course_pars[h], 2)
        cls = "text-success fw-bold" if diff < 0 else ("text-danger fw-bold" if diff > 0.3 else "")
        nc.append(f"<td class='{cls}'>{fmt_topar(diff)}</td>")
    f9n = round(sum(avg_net[:9]) - fp, 2)
    b9n = round(sum(avg_net[9:]) - bp, 2)
    s += hole_row(nc, fmt_topar(f9n), fmt_topar(b9n), fmt_topar(round(f9n+b9n, 2)), "Avg Player Net To-Par")

    # Team net avg to-par
    tc = []
    for h in range(18):
        diff = round(team_avg[h] - course_pars[h], 2)
        cls = "text-danger fw-bold" if diff > 0.3 else ("text-success fw-bold" if diff < -0.3 else "")
        tc.append(f"<td class='{cls}'>{fmt_topar(diff)}</td>")
    f9t = round(sum(team_avg[:9]) - fp, 2)
    b9t = round(sum(team_avg[9:]) - bp, 2)
    s += hole_row(tc, fmt_topar(f9t), fmt_topar(b9t), fmt_topar(round(f9t+b9t, 2)), "Team Net Avg To-Par")

    # Birdie%
    bc, bf9, bb9 = [], 0, 0
    for h in range(18):
        bd = scoring_dist[h]
        cnt = bd["birdie"] + bd["eagle_or_better"]
        pct = round(cnt / n_players * 100) if n_players else 0
        if h < 9: bf9 += cnt
        else:     bb9 += cnt
        bc.append(f"<td class='{'text-success fw-bold' if pct > 20 else ''}'>{pct}%</td>")
    s += hole_row(bc,
                  f"{round(bf9/(n_players*9)*100) if n_players else 0}%",
                  f"{round(bb9/(n_players*9)*100) if n_players else 0}%",
                  f"{round((bf9+bb9)/(n_players*18)*100) if n_players else 0}%", "Birdie%")

    # Bogey+%
    bgc, bgf9, bgb9 = [], 0, 0
    for h in range(18):
        bd = scoring_dist[h]
        cnt = bd["bogey"] + bd["double_plus"]
        pct = round(cnt / n_players * 100) if n_players else 0
        if h < 9: bgf9 += cnt
        else:     bgb9 += cnt
        bgc.append(f"<td class='{'text-danger fw-bold' if pct > 50 else ''}'>{pct}%</td>")
    s += hole_row(bgc,
                  f"{round(bgf9/(n_players*9)*100) if n_players else 0}%",
                  f"{round(bgb9/(n_players*9)*100) if n_players else 0}%",
                  f"{round((bgf9+bgb9)/(n_players*18)*100) if n_players else 0}%", "Bogey+%")

    s += "</tbody></table></div>"
    return s

# Get round dates
r1_date = next((r["date"] for t in teams for label, r in t["rounds"].items() if label == "R1" and r.get("date")), "Sat Feb 28")
r2_date = next((r["date"] for t in teams for label, r in t["rounds"].items() if label == "R2" and r.get("date")), "Sun Mar 1")

n_r1 = len([p for p in r1_players_rnd if len(p["holes_gross"]) == 18])
n_r2 = len([p for p in r2_players_rnd if len(p["holes_gross"]) == 18])
n_all = len([p for p in players if len(p["holes_gross"]) == 18])

HTML += f'<p class="text-muted small mt-4 mb-1">Scorecard rows: Avg Player Gross To-Par · Avg Team Gross To-Par (best-ball gross) · Avg Player Net To-Par · Avg Team Net To-Par (best-ball net) · Birdie% · Bogey+%</p>'

# R1 scorecard
HTML += make_scorecard(
    f'<i class="bi bi-calendar-event me-1"></i>R1 — {r1_date}',
    r1_hole_avg_gross, r1_hole_avg_net, r1_hole_scoring_dist, r1_team_hole_avg, r1_team_gross_hole_avg, n_r1)

# R2 scorecard
if r2_players_rnd:
    HTML += make_scorecard(
        f'<i class="bi bi-calendar-event me-1"></i>R2 — {r2_date}',
        r2_hole_avg_gross, r2_hole_avg_net, r2_hole_scoring_dist, r2_team_hole_avg, r2_team_gross_hole_avg, n_r2)

# Combined scorecard
HTML += make_scorecard(
    '<i class="bi bi-collection me-1"></i>Combined — R1 + R2',
    hole_avg_gross, hole_avg_net, hole_scoring_dist, team_hole_avg, team_gross_hole_avg, n_all)

HTML += "</div></div>"

# ═══ PARTNER ANALYSIS TAB ═══
HTML += """
<div class="tab-pane fade" id="tab-contrib">
  <div class="section-card">
    <h2><i class="bi bi-people-fill me-2"></i>Partner Contribution – R1 + R2 Combined (36 Holes)</h2>
    <p class="text-muted">How many holes each player had the team's best net score (per hole) across both rounds. Ties = both players had equal net scores.</p>
    <canvas id="contribChart" style="max-height:500px"></canvas>
    <div class="table-responsive mt-3">
      <table class="table table-sm table-hover" id="contribTable">
        <thead class="table-dark">
          <tr>
            <th>Pos</th><th>Team</th>
            <th><span class="badge badge-a">A Player</span> Holes Won</th>
            <th><span class="badge badge-b">B Player</span> Holes Won</th>
            <th>Ties</th>
            <th>A HC</th><th>B HC</th>
            <th>A 36-Total</th><th>B 36-Total</th>
          </tr>
        </thead>
        <tbody>
"""

contrib_data_a = []
contrib_data_b = []
contrib_labels = []

for i, t in enumerate(teams):
    contrib = None
    for c in a_contrib:
        if c["team"] == t["team_name"]:
            contrib = c
            break

    if not contrib:
        continue

    # Reference players from first completed round (for HC/name)
    ref_players = []
    for label, r in t["rounds"].items():
        if r["completed"] and r["players"]:
            ref_players = r["players"]
            break
    if not ref_players:
        continue

    ap = next((p for p in ref_players if p["role"] == "A"), {})
    bp = next((p for p in ref_players if p["role"] == "B"), {})

    # 36-hole totals from players_agg
    ap_agg = next((p for p in players_agg if p["name"] == ap.get("name") and p["team"] == t["team_name"]), {})
    bp_agg = next((p for p in players_agg if p["name"] == bp.get("name") and p["team"] == t["team_name"]), {})

    contrib_labels.append(t["team_name"][:25])
    contrib_data_a.append(contrib["a"])
    contrib_data_b.append(contrib["b"])

    total_holes = contrib["total_holes"]
    a_pct = round(contrib["a"] / total_holes * 100)
    b_pct = round(contrib["b"] / total_holes * 100)
    tie_pct = round(contrib["ties"] / total_holes * 100)

    bar_a = f'<div class="d-flex align-items-center gap-2"><span class="fw-bold">{contrib["a"]}</span><div class="flex-grow-1" style="height:12px;background:#e0e0e0;border-radius:4px"><div style="width:{a_pct}%;height:100%;background:#1a5c2a;border-radius:4px"></div></div></div>'
    bar_b = f'<div class="d-flex align-items-center gap-2"><span class="fw-bold">{contrib["b"]}</span><div class="flex-grow-1" style="height:12px;background:#e0e0e0;border-radius:4px"><div style="width:{b_pct}%;height:100%;background:#2c3e8c;border-radius:4px"></div></div></div>'

    a36 = ap_agg.get("total_gross", "")
    b36 = bp_agg.get("total_gross", "")

    HTML += f"""
          <tr>
            <td><span class="pos-badge">{t['pos']}</span></td>
            <td class="fw-semibold">{t['team_name']}</td>
            <td class="role-a">{bar_a}</td>
            <td class="role-b">{bar_b}</td>
            <td class="text-muted">{contrib['ties']}</td>
            <td class="role-a" data-order="{hc_sort(fmt_hc(ap.get('handicap')))}">{fmt_hc(ap.get('handicap'))}</td>
            <td class="role-b" data-order="{hc_sort(fmt_hc(bp.get('handicap')))}">{fmt_hc(bp.get('handicap'))}</td>
            <td class="role-a">{a36}</td>
            <td class="role-b">{b36}</td>
          </tr>
"""

HTML += """
        </tbody>
      </table>
    </div>
  </div>
</div>
"""

# ═══ HANDICAP ANALYSIS TAB ═══
hc_a_vals = [p["handicap"] for p in a_players if p["handicap"] is not None]
hc_b_vals = [p["handicap"] for p in b_players if p["handicap"] is not None]
gross_a_vals = [p["gross"] for p in a_players if p["handicap"] is not None]
gross_b_vals = [p["gross"] for p in b_players if p["handicap"] is not None]

# Top performers relative to handicap
top_over = players_with_diff[:5]  # best (most negative = played above hc)
top_under = list(reversed(players_with_diff[-5:]))  # worst

HTML += """
<div class="tab-pane fade" id="tab-hc">
  <div class="section-card">
    <h2><i class="bi bi-graph-up me-2"></i>Handicap &amp; Performance Analysis</h2>
    <div class="row">
      <div class="col-md-6">
        <canvas id="hcScatterA"></canvas>
        <p class="text-muted small text-center mt-1">A Players: Handicap vs Gross Score (lower = better)</p>
      </div>
      <div class="col-md-6">
        <canvas id="hcScatterB"></canvas>
        <p class="text-muted small text-center mt-1">B Players: Handicap vs Gross Score</p>
      </div>
    </div>
    <div class="row mt-3">
      <div class="col-md-6">
        <h5 class="text-success">🏆 Played Best vs Handicap (36-Hole)</h5>
        <table class="table table-sm">
          <thead><tr><th>Player</th><th>Role</th><th>HC</th><th>Gross</th><th>vs Expected</th></tr></thead>
          <tbody>
"""
for p, diff in top_over:
    HTML += f"<tr><td>{p['name']}</td><td>{'A' if p['role']=='A' else 'B'}</td><td>{fmt_hc(p['handicap'])}</td><td>{p['total_gross']}</td><td class='score-red fw-bold'>{diff:+d}</td></tr>"

HTML += """
          </tbody>
        </table>
      </div>
      <div class="col-md-6">
        <h5 class="text-danger">⛳ Most Over Handicap (36-Hole)</h5>
        <table class="table table-sm">
          <thead><tr><th>Player</th><th>Role</th><th>HC</th><th>Gross</th><th>vs Expected</th></tr></thead>
          <tbody>
"""
for p, diff in top_under:
    HTML += f"<tr><td>{p['name']}</td><td>{'A' if p['role']=='A' else 'B'}</td><td>{fmt_hc(p['handicap'])}</td><td>{p['total_gross']}</td><td class='score-green fw-bold'>{diff:+d}</td></tr>"

HTML += f"""
          </tbody>
        </table>
      </div>
    </div>
    <div class="row mt-3">
      <div class="col-md-6">
        <canvas id="hcDistChart"></canvas>
      </div>
      <div class="col-md-6">
        <canvas id="frontBackChart"></canvas>
      </div>
    </div>
  </div>
</div>

</div><!-- end tab-content -->

</div><!-- end container -->

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
<script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
<script src="https://cdn.datatables.net/1.13.8/js/jquery.dataTables.min.js"></script>
<script src="https://cdn.datatables.net/1.13.8/js/dataTables.bootstrap5.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.2/dist/chart.umd.min.js"></script>

<script>
$(document).ready(function() {{
  $('#standingsTable').DataTable({{ paging: false, searching: false, info: false, order: [[4,'asc']] }});
  $('#playersTable').DataTable({{ paging: false, order: [[6,'asc']] }});
  $('#contribTable').DataTable({{ paging: false, order: [[0,'asc']], searching: false, info: false }});
}});

const GREENS = ['#1a5c2a','#2d8c4e','#3da862','#4fc478','#8fd8a8','#c5ecd4'];
const BLUES  = ['#1a3c8c','#2c5cbf','#4a7de0','#7ca8f0','#aecbf8'];

// ── Score distribution chart ──────────────────────────────────────────────
new Chart(document.getElementById('scoreDistChart'), {{
  type: 'bar',
  data: {{
    labels: {js([t['team_name'][:20] for t in teams])},
    datasets: [{{
      label: 'R1 Net Score',
      data: {js([int(t['R1']) if t['R1'] else None for t in teams])},
      backgroundColor: {js(['#c0392b' if t['R1'] and int(t['R1']) < par_total else '#2d8c4e' for t in teams])},
    }}]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'R1 Team Net Scores' }} }},
    scales: {{ y: {{ min: 60, title: {{ display: true, text: 'Net Score' }} }} }},
    indexAxis: 'y',
  }}
}});

// ── Position finishes bar ─────────────────────────────────────────────────
const posGroups = {{ '1': 0, '2-5': 0, '6-10': 0, '11-15': 0, '16-20': 0, '21+': 0 }};
{js([int(t['R1']) for t in teams if t['R1']])}.forEach((s,i) => {{
  if (s <= 64) posGroups['1']++;
  else if (s <= 65) posGroups['2-5']++;
  else if (s <= 66) posGroups['6-10']++;
  else if (s <= 67) posGroups['11-15']++;
  else if (s <= 68) posGroups['16-20']++;
  else posGroups['21+']++;
}});
new Chart(document.getElementById('positionChart'), {{
  type: 'doughnut',
  data: {{
    labels: ['64 (-8)','65 (-7)','66 (-6)','67 (-5)','68 (-4)','69+'],
    datasets: [{{ data: Object.values(posGroups), backgroundColor: GREENS }}]
  }},
  options: {{
    plugins: {{
      title: {{ display: true, text: 'R1 Score Distribution' }},
      legend: {{ position: 'right' }}
    }}
  }}
}});

// ── Gross distribution ────────────────────────────────────────────────────
const grossBuckets = {{}};
{js([p['gross'] for p in players])}.forEach(g => {{
  const b = Math.floor(g/5)*5;
  grossBuckets[b] = (grossBuckets[b] || 0) + 1;
}});
const gbKeys = Object.keys(grossBuckets).sort((a,b)=>+a-+b);
new Chart(document.getElementById('grossDistChart'), {{
  type: 'bar',
  data: {{
    labels: gbKeys.map(k => `${{k}}-${{+k+4}}`),
    datasets: [{{
      label: 'Players',
      data: gbKeys.map(k => grossBuckets[k]),
      backgroundColor: '#2d8c4e'
    }}]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Gross Score Distribution' }} }},
    scales: {{ y: {{ title: {{ display: true, text: '# Players' }} }} }}
  }}
}});

// ── A vs B gross comparison ───────────────────────────────────────────────
new Chart(document.getElementById('aVsBGrossChart'), {{
  type: 'bar',
  data: {{
    labels: ['Avg Gross','Avg Net','Avg Handicap'],
    datasets: [
      {{
        label: 'A Players',
        data: [
          {round(statistics.mean(p['gross'] for p in a_players), 1)},
          {round(statistics.mean(p['net'] for p in a_players if p['net']), 1)},
          {round(statistics.mean(p['handicap'] for p in a_players if p['handicap'] is not None), 1)}
        ],
        backgroundColor: '#1a5c2a'
      }},
      {{
        label: 'B Players',
        data: [
          {round(statistics.mean(p['gross'] for p in b_players), 1)},
          {round(statistics.mean(p['net'] for p in b_players if p['net']), 1)},
          {round(statistics.mean(p['handicap'] for p in b_players if p['handicap'] is not None), 1)}
        ],
        backgroundColor: '#2c3e8c'
      }}
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'A vs B Player Averages' }} }}
  }}
}});

// ── Net distribution ──────────────────────────────────────────────────────
const netBuckets = {{}};
{js([p['net'] for p in players if p['net']])}.forEach(n => {{
  const b = Math.floor(n/5)*5;
  netBuckets[b] = (netBuckets[b] || 0) + 1;
}});
const nbKeys = Object.keys(netBuckets).sort((a,b)=>+a-+b);
new Chart(document.getElementById('netDistChart'), {{
  type: 'bar',
  data: {{
    labels: nbKeys.map(k => `${{k}}-${{+k+4}}`),
    datasets: [{{ label: 'Players', data: nbKeys.map(k => netBuckets[k]), backgroundColor: '#c8a951' }}]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Net Score Distribution' }} }},
    scales: {{ y: {{ title: {{ display: true, text: '# Players' }} }} }}
  }}
}});

// ── Hole average to-par chart (combined R1+R2) ────────────────────────────
const holeGrossToParData = {js([round(hole_avg_gross[h] - course_pars[h], 2) for h in range(18)])};
const holeNetToParData   = {js([round(hole_avg_net[h]   - course_pars[h], 2) for h in range(18)])};
new Chart(document.getElementById('holeAvgChart'), {{
  type: 'bar',
  data: {{
    labels: {js([f'H{h} (p{p})' for h, p in zip(hole_nums, course_pars)])},
    datasets: [
      {{
        label: 'Avg Gross To-Par',
        data: holeGrossToParData,
        backgroundColor: holeGrossToParData.map(v => v <= -0.5 ? '#1a5c2a' : v <= 0 ? '#2d8c4e' : v <= 0.5 ? '#f39c12' : '#c0392b'),
        order: 2
      }},
      {{
        label: 'Avg Player Net To-Par',
        data: holeNetToParData,
        type: 'line',
        borderColor: '#2c3e8c',
        borderWidth: 2,
        pointRadius: 4,
        pointBackgroundColor: '#2c3e8c',
        fill: false,
        order: 1
      }}
    ]
  }},
  options: {{
    plugins: {{
      title: {{ display: true, text: 'Avg Gross To-Par per Hole – R1 + R2 Combined' }},
    }},
    scales: {{
      y: {{ title: {{ display: true, text: 'Strokes vs Par' }},
             ticks: {{ callback: v => (v >= 0 ? '+' : '') + v }} }}
    }}
  }}
}});

// ── Team net per hole ────────────────────────────────────────────────────
new Chart(document.getElementById('teamHoleChart'), {{
  type: 'bar',
  data: {{
    labels: {js([f'H{h}' for h in hole_nums])},
    datasets: [
      {{
        label: 'Avg Team Net',
        data: {js(team_hole_avg)},
        backgroundColor: {js(['#c0392b' if v - p > 0 else '#2d8c4e' for v, p in zip(team_hole_avg, course_pars)])},
        order: 2
      }},
      {{
        label: 'Par',
        data: {js(course_pars)},
        type: 'line',
        borderColor: '#333',
        borderWidth: 2,
        pointRadius: 0,
        fill: false,
        order: 1
      }}
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Average Team Best Ball Net per Hole' }} }},
    scales: {{ y: {{ min: 2 }} }}
  }}
}});

// ── Scoring distribution stacked bar ─────────────────────────────────────
const sdist = {js(hole_scoring_dist)};
new Chart(document.getElementById('scoringDistChart'), {{
  type: 'bar',
  data: {{
    labels: {js([f'H{h} (par {p})' for h, p in zip(hole_nums, course_pars)])},
    datasets: [
      {{ label: 'Eagle or Better', data: sdist.map(d=>d.eagle_or_better), backgroundColor: '#1a5c2a', stack: 's' }},
      {{ label: 'Birdie', data: sdist.map(d=>d.birdie), backgroundColor: '#2d8c4e', stack: 's' }},
      {{ label: 'Par', data: sdist.map(d=>d.par), backgroundColor: '#c8a951', stack: 's' }},
      {{ label: 'Bogey', data: sdist.map(d=>d.bogey), backgroundColor: '#e67e22', stack: 's' }},
      {{ label: 'Double+', data: sdist.map(d=>d.double_plus), backgroundColor: '#c0392b', stack: 's' }},
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Scoring Distribution per Hole (all players)' }} }},
    scales: {{ y: {{ stacked: true, title: {{ display: true, text: '# Players' }} }}, x: {{ stacked: true }} }}
  }}
}});

// ── Contribution chart ───────────────────────────────────────────────────
new Chart(document.getElementById('contribChart'), {{
  type: 'bar',
  data: {{
    labels: {js(contrib_labels)},
    datasets: [
      {{ label: 'A Player Holes Won', data: {js(contrib_data_a)}, backgroundColor: '#1a5c2a' }},
      {{ label: 'B Player Holes Won', data: {js(contrib_data_b)}, backgroundColor: '#2c3e8c' }},
    ]
  }},
  options: {{
    indexAxis: 'y',
    plugins: {{ title: {{ display: true, text: 'Holes with Best Net Score per Player (18 total)' }} }},
    scales: {{
      x: {{ stacked: false, max: 18, title: {{ display: true, text: '# Holes' }} }}
    }}
  }}
}});

// ══════════════════════════════════════════════════════════════════════════
// A VS B GROUP CHARTS
// ══════════════════════════════════════════════════════════════════════════

// ── Gross score overlapping distribution ──────────────────────────────────
const avbGrossKeys = {js(all_gross_keys)};
const avbGrossA    = {js([a_gbkts.get(k, 0) for k in all_gross_keys])};
const avbGrossB    = {js([b_gbkts.get(k, 0) for k in all_gross_keys])};
new Chart(document.getElementById('avbGrossDist'), {{
  type: 'bar',
  data: {{
    labels: avbGrossKeys.map(k => `${{k}}–${{k+4}}`),
    datasets: [
      {{ label: 'A Players', data: avbGrossA, backgroundColor: 'rgba(26,92,42,0.75)', borderColor: '#1a5c2a', borderWidth: 1 }},
      {{ label: 'B Players', data: avbGrossB, backgroundColor: 'rgba(44,62,140,0.75)', borderColor: '#2c3e8c', borderWidth: 1 }},
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Gross Score Distribution – A vs B' }} }},
    scales: {{
      y: {{ title: {{ display: true, text: '# Players' }}, ticks: {{ stepSize: 1 }} }},
      x: {{ title: {{ display: true, text: 'Gross Score Range' }} }}
    }}
  }}
}});

// ── Differential (vs handicap) distribution ───────────────────────────────
const avbDiffKeys = {js(all_diff_keys)};
const avbDiffA    = {js([a_diff_bkts.get(k, 0) for k in all_diff_keys])};
const avbDiffB    = {js([b_diff_bkts.get(k, 0) for k in all_diff_keys])};
new Chart(document.getElementById('avbDiffDist'), {{
  type: 'bar',
  data: {{
    labels: avbDiffKeys,
    datasets: [
      {{ label: 'A Players', data: avbDiffA, backgroundColor: 'rgba(26,92,42,0.75)', borderColor: '#1a5c2a', borderWidth: 1 }},
      {{ label: 'B Players', data: avbDiffB, backgroundColor: 'rgba(44,62,140,0.75)', borderColor: '#2c3e8c', borderWidth: 1 }},
    ]
  }},
  options: {{
    plugins: {{
      title: {{ display: true, text: 'Score Differential vs Handicap – A vs B' }},
      subtitle: {{ display: true, text: 'Gross – (Par + HC)  ·  negative = played better than handicap' }}
    }},
    scales: {{
      y: {{ title: {{ display: true, text: '# Players' }}, ticks: {{ stepSize: 1 }} }},
      x: {{ title: {{ display: true, text: 'Shots Over/Under Expected' }} }}
    }}
  }}
}});

// ── Scoring category comparison ───────────────────────────────────────────
new Chart(document.getElementById('avbScoringCats'), {{
  type: 'bar',
  data: {{
    labels: ['Eagle/Better', 'Birdie', 'Par', 'Bogey', 'Double+'],
    datasets: [
      {{
        label: 'A Players',
        data: [{a_cats['eagle_or_better']}, {a_cats['birdie']}, {a_cats['par']}, {a_cats['bogey']}, {a_cats['double_plus']}],
        backgroundColor: '#1a5c2a'
      }},
      {{
        label: 'B Players',
        data: [{b_cats['eagle_or_better']}, {b_cats['birdie']}, {b_cats['par']}, {b_cats['bogey']}, {b_cats['double_plus']}],
        backgroundColor: '#2c3e8c'
      }}
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Scoring Category % (per hole played)' }} }},
    scales: {{
      y: {{ title: {{ display: true, text: '% of Holes Played' }} }}
    }}
  }}
}});

// ── Front 9 / Back 9 grouped bar ─────────────────────────────────────────
new Chart(document.getElementById('avbFrontBack'), {{
  type: 'bar',
  data: {{
    labels: ['Front 9 Avg', 'Back 9 Avg', 'Total Avg'],
    datasets: [
      {{
        label: 'A Players',
        data: [{stats_a['avg_f9']}, {stats_a['avg_b9']}, {stats_a['avg_gross']}],
        backgroundColor: '#1a5c2a'
      }},
      {{
        label: 'B Players',
        data: [{stats_b['avg_f9']}, {stats_b['avg_b9']}, {stats_b['avg_gross']}],
        backgroundColor: '#2c3e8c'
      }},
      {{
        label: 'Course Par',
        data: [{FRONT9_PAR}, {BACK9_PAR}, {par_total}],
        backgroundColor: '#c8a951'
      }}
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Front 9 vs Back 9 Gross Average' }} }},
    scales: {{
      y: {{
        min: {min(stats_a['avg_f9'], stats_b['avg_f9'], FRONT9_PAR) - 3:.0f},
        title: {{ display: true, text: 'Avg Gross Score' }}
      }}
    }}
  }}
}});

// ── Hole-by-hole avg gross A vs B vs par ──────────────────────────────────
new Chart(document.getElementById('avbHoleChart'), {{
  type: 'bar',
  data: {{
    labels: {js([f'H{h} (p{p})' for h, p in zip(hole_nums, course_pars)])},
    datasets: [
      {{
        label: 'A Players Avg',
        data: {js(a_hole_avg_gross)},
        backgroundColor: 'rgba(26,92,42,0.8)',
        order: 3
      }},
      {{
        label: 'B Players Avg',
        data: {js(b_hole_avg_gross)},
        backgroundColor: 'rgba(44,62,140,0.8)',
        order: 4
      }},
      {{
        label: 'Par',
        data: {js(course_pars)},
        type: 'line',
        borderColor: '#c8a951',
        borderWidth: 2,
        pointRadius: 0,
        fill: false,
        order: 1
      }}
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Avg Gross per Hole – A Players vs B Players vs Par' }} }},
    scales: {{
      y: {{ min: 2, title: {{ display: true, text: 'Score' }} }}
    }}
  }}
}});

// ── HC vs Gross scatter A players ─────────────────────────────────────────
new Chart(document.getElementById('hcScatterA'), {{
  type: 'scatter',
  data: {{
    datasets: [{{
      label: 'A Players',
      data: {js([{"x": hc, "y": g} for hc, g in hc_vs_gross_a])},
      backgroundColor: '#1a5c2a',
      pointRadius: 6,
    }}]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'A Player: Handicap vs Gross' }} }},
    scales: {{
      x: {{ title: {{ display: true, text: 'Handicap' }} }},
      y: {{ title: {{ display: true, text: 'Gross Score' }} }}
    }}
  }}
}});

new Chart(document.getElementById('hcScatterB'), {{
  type: 'scatter',
  data: {{
    datasets: [{{
      label: 'B Players',
      data: {js([{"x": hc, "y": g} for hc, g in hc_vs_gross_b])},
      backgroundColor: '#2c3e8c',
      pointRadius: 6,
    }}]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'B Player: Handicap vs Gross' }} }},
    scales: {{
      x: {{ title: {{ display: true, text: 'Handicap' }} }},
      y: {{ title: {{ display: true, text: 'Gross Score' }} }}
    }}
  }}
}});

// ── HC distribution ───────────────────────────────────────────────────────
new Chart(document.getElementById('hcDistChart'), {{
  type: 'bar',
  data: {{
    labels: ['+2','+1','0','1','2','3','4','5','6','7','8','9','10','11','12','13','14','15','16+'],
    datasets: [
      {{ label: 'A Players', data: {js([sum(1 for p in a_agg if p['handicap'] == hc) for hc in [-2,-1,*range(17)]])}, backgroundColor: '#1a5c2a' }},
      {{ label: 'B Players', data: {js([sum(1 for p in b_agg if p['handicap'] == hc) for hc in [-2,-1,*range(17)]])}, backgroundColor: '#2c3e8c' }},
    ]
  }},
  options: {{
    plugins: {{ title: {{ display: true, text: 'Handicap Distribution by Role' }} }},
    scales: {{ y: {{ title: {{ display: true, text: '# Players' }} }} }}
  }}
}});

// ── Front vs Back 9 scatter ───────────────────────────────────────────────
new Chart(document.getElementById('frontBackChart'), {{
  type: 'scatter',
  data: {{
    datasets: [
      {{
        label: 'A Players',
        data: {js([{"x": p['front9'], "y": p['back9'], "label": p['name']} for p in a_players])},
        backgroundColor: '#1a5c2a',
        pointRadius: 7,
      }},
      {{
        label: 'B Players',
        data: {js([{"x": p['front9'], "y": p['back9'], "label": p['name']} for p in b_players])},
        backgroundColor: '#2c3e8c',
        pointRadius: 7,
      }}
    ]
  }},
  options: {{
    plugins: {{
      title: {{ display: true, text: 'Front 9 vs Back 9 Gross' }},
      tooltip: {{
        callbacks: {{
          label: ctx => `${{ctx.dataset.data[ctx.dataIndex].label || ''}}: F9=${{ctx.parsed.x}} B9=${{ctx.parsed.y}}`
        }}
      }}
    }},
    scales: {{
      x: {{ title: {{ display: true, text: 'Front 9' }} }},
      y: {{ title: {{ display: true, text: 'Back 9' }} }}
    }}
  }}
}});

</script>
</body>
</html>
"""

with open("dashboard.html", "w", encoding="utf-8") as f:
    f.write(HTML)
print("Dashboard saved to dashboard.html")
print(f"  {len(teams)} teams | {len(players)} players | {len(hole_nums)} holes analyzed")
