"""
RBCC 15 & Under Feb 2026 Golf Tournament Scraper
Extracts team standings and individual player scores from GolfGenius
"""

import json
import re
import time
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://rbcc-15underfeb2026.golfgenius.com"
TOURNAMENT_URL = f"{BASE_URL}/v2tournaments/12417793258984327640?player_stats_for_portal=true&round_index=2"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Referer": f"{BASE_URL}/leagues/12417792908441176358/widgets/tournament_results?shared=false",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

session = requests.Session()
session.headers.update(HEADERS)


def parse_net_line_row(tr):
    """Parse a net-line <tr> to extract player info and scores."""
    # Player name + handicap from link text
    link = tr.find('a')
    player_text = link.get_text(strip=True) if link else ""
    hc_match = re.search(r'\((\+?\d+)\)', player_text)
    if hc_match:
        raw = hc_match.group(1)
        handicap = -int(raw[1:]) if raw.startswith('+') else int(raw)
    else:
        handicap = None
    name = re.sub(r'\s*\(\+?\d+\)', '', player_text).strip()

    # Hole scores: in score_box spans
    score_boxes = tr.find_all('span', class_='score_box')
    holes_gross = [int(sb.get_text(strip=True)) for sb in score_boxes]

    # Handicap strokes: holes with '●' in handicap-dots div
    hole_cells = tr.find_all('td', class_=re.compile(r'^hole\d+'))
    strokes = []
    for cell in hole_cells:
        dots = cell.find('div', class_='handicap-dots')
        strokes.append(1 if dots and '●' in dots.get_text() else 0)

    # In/out/gross/net from summary cells
    sum_front = tr.find('td', class_='sum_front')
    sum_back = tr.find('td', class_='sum_back')
    total_td = tr.find('td', class_='total_score') or tr.find('td', class_='total')
    net_td = tr.find('td', class_='net')

    def safe_int(td):
        if td:
            t = td.get_text(strip=True)
            try: return int(t)
            except: return None
        return None

    front9 = safe_int(sum_front)
    back9 = safe_int(sum_back)
    gross = (front9 or 0) + (back9 or 0) if (front9 is not None and back9 is not None) else None
    net_val = safe_int(net_td) if net_td else (gross - handicap if gross and handicap is not None else None)

    # Net per hole = gross - stroke
    holes_net = []
    if len(holes_gross) == 18 and len(strokes) == 18:
        holes_net = [g - s for g, s in zip(holes_gross, strokes)]

    has_scores = bool(holes_gross and gross and gross > 0)

    return {
        "name": name,
        "handicap": handicap,
        "holes_gross": holes_gross,
        "holes_net": holes_net,
        "handicap_strokes": strokes,
        "front9": front9,
        "back9": back9,
        "gross": gross,
        "net": net_val,
        "has_scores": has_scores,
    }


def parse_score_row(tr):
    """Parse a Net Score or To Par row into a list of 18 ints."""
    tds = tr.find_all('td')
    scores = []
    for td in tds:
        cls = td.get('class', [])
        cls_str = ' '.join(cls)
        # Skip name, out, in, total cells
        if any(x in cls_str for x in ['name', 'sum_front', 'sum_back', 'total', 'net', 'out_', 'in_']):
            continue
        txt = td.get_text(strip=True)
        try:
            scores.append(int(txt))
        except:
            pass
    return scores[:18]


def parse_team_detail(html):
    """Parse the team detail page; return list of round dicts."""
    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table', class_='detail_table')
    if not table:
        return []

    rounds = []
    current_round = None

    for tr in table.find_all('tr'):
        cls = tr.get('class', [])
        cls_str = ' '.join(cls)
        text = tr.get_text(separator=' ', strip=True)

        # Round header rows
        if 'header_row' in cls_str:
            strong = tr.find('strong')
            if strong:
                date_text = strong.get_text(strip=True)
                # New round starts
                if current_round is not None:
                    rounds.append(current_round)
                current_round = {
                    "date": date_text,
                    "players": [],
                    "team_net_per_hole": [],
                    "to_par_per_hole": [],
                }
            continue

        if current_round is None:
            continue

        # Player score rows
        if 'net-line' in cls_str or tr.get('data-net-name'):
            player = parse_net_line_row(tr)
            current_round["players"].append(player)

        # Net Score row
        elif 'Net Score' in text:
            current_round["team_net_per_hole"] = parse_score_row(tr)

        # To Par row
        elif 'To Par' in text:
            current_round["to_par_per_hole"] = parse_score_row(tr)

    if current_round is not None:
        rounds.append(current_round)

    # Determine which rounds are completed
    for r in rounds:
        r["completed"] = any(p["has_scores"] for p in r["players"])

    return rounds


def get_team_detail(aggregate_id):
    url = f"{BASE_URL}/tournaments2/details/{aggregate_id}"
    resp = session.get(url)
    return parse_team_detail(resp.text) if resp.status_code == 200 else []


def scrape_standings():
    """Scrape main standings table."""
    print("Fetching tournament standings...")
    resp = session.get(TOURNAMENT_URL)
    soup = BeautifulSoup(resp.text, 'html.parser')

    teams = []
    for tr in soup.find_all('tr', class_=re.compile(r'aggregate-row')):
        agg_id = tr.get('data-aggregate-id', '')
        team_name = tr.get('data-aggregate-name', '')

        pos_td = tr.find('td', class_='pos')
        pos = pos_td.get_text(strip=True) if pos_td else '?'

        score_td = tr.find('td', class_=re.compile(r'score'))
        to_par = score_td.get_text(strip=True) if score_td else ''

        round_tds = tr.find_all('td', class_=re.compile(r'past_round_total'))
        r1 = round_tds[0].get_text(strip=True) if len(round_tds) > 0 else ''
        r2 = round_tds[1].get_text(strip=True) if len(round_tds) > 1 else ''

        total_td = tr.find('td', class_=re.compile(r'\btotal\b'))
        total = total_td.get_text(strip=True) if total_td else ''

        teams.append({
            "pos": pos,
            "team_name": team_name,
            "aggregate_id": agg_id,
            "to_par": to_par,
            "R1": r1,
            "R2": r2,
            "total_net": total,
        })

    print(f"Found {len(teams)} teams")
    return teams


def derive_course_pars(net_holes, to_par_holes):
    """Hole par = net_score - to_par on that hole."""
    if len(net_holes) == 18 and len(to_par_holes) == 18:
        return [n - t for n, t in zip(net_holes, to_par_holes)]
    return []


def main():
    teams = scrape_standings()
    print(f"\nProcessing {len(teams)} teams...\n")

    course_pars = []
    all_teams = []

    for i, team in enumerate(teams):
        print(f"[{i+1}/{len(teams)}] {team['team_name']}")
        rounds = get_team_detail(team['aggregate_id'])

        # Try to derive course pars from first completed round
        if not course_pars:
            for r in rounds:
                if r['completed'] and len(r['team_net_per_hole']) == 18:
                    course_pars = derive_course_pars(
                        r['team_net_per_hole'], r['to_par_per_hole']
                    )
                    if course_pars:
                        print(f"  Derived pars: {course_pars}")
                    break

        # Assign round numbers (completed = R1, in-progress = R2)
        # Rounds are ordered most-recent first in the HTML
        rounds_out = {}
        round_labels = []
        for r in reversed(rounds):  # oldest first
            if r['completed']:
                label = f"R{len([l for l in round_labels if 'R' in l and 'inprog' not in l]) + 1}"
            else:
                label = f"R{len(round_labels) + 1}_inprog"
            round_labels.append(label)
            rounds_out[label] = r

        # Assign player roles (A = first player, B = second)
        for label, r in rounds_out.items():
            for j, p in enumerate(r['players']):
                p['role'] = 'A' if j == 0 else 'B'

        all_teams.append({**team, "rounds": rounds_out})
        time.sleep(0.25)

    # Save JSON
    output = {
        "tournament": "RBCC 15 & Under - Feb 2026",
        "course": "RBCC (GOLD - Men)",
        "course_pars": course_pars,
        "course_par_total": sum(course_pars) if course_pars else 72,
        "teams": all_teams,
    }
    with open("tournament_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"\nSaved tournament_data.json")

    # Print quick summary
    print(f"\nCourse pars: {course_pars}")
    print(f"Total par: {sum(course_pars) if course_pars else '?'}")
    print("\n=== STANDINGS ===")
    for t in all_teams:
        print(f"  {t['pos']:4s} | {t['team_name']:<35} | R1:{t['R1']:>4} | R2:{t['R2']:>4}")
        for label, r in t['rounds'].items():
            if r['completed']:
                for p in r['players']:
                    print(f"         {p['role']}: {p['name']:<25} HC:{str(p['handicap']):>3} Gross:{str(p['gross']):>4} Net:{str(p['net']):>4}")
                break

    return output


if __name__ == "__main__":
    main()
