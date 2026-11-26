"""
RBCC Deep Freeze 2026 - Best Ball Scraper
Uses Playwright to handle GGID login + AJAX-loaded flight results.
Flights: Blue, White, White/Gold, Gold
Rounds: R1 = Sat Mar 21, R2 = Sun Mar 22
"""

import asyncio
import json
import re
import time
import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

PAGE_URL  = "https://www.golfgenius.com/pages/12437492655942813923"
BASE_URL  = "https://www.golfgenius.com"
GGID      = "DF2026"

# Best Ball tournament spec ID — used to find the right flight links
BEST_BALL_SPEC_ID = "12437492865054034405"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


# ---------------------------------------------------------------------------
# HTML parsers (same logic as before)
# ---------------------------------------------------------------------------

def parse_net_line_row(tr):
    link = tr.find('a')
    player_text = link.get_text(strip=True) if link else ""
    hc_match = re.search(r'\((\+?\d+)\)', player_text)
    if hc_match:
        raw = hc_match.group(1)
        handicap = -int(raw[1:]) if raw.startswith('+') else int(raw)
    else:
        handicap = None
    name = re.sub(r'\s*\(\+?\d+\)', '', player_text).strip()

    score_boxes = tr.find_all('span', class_='score_box')
    holes_gross = [int(sb.get_text(strip=True)) for sb in score_boxes]

    hole_cells = tr.find_all('td', class_=re.compile(r'^hole\d+'))
    strokes = []
    for cell in hole_cells:
        dots = cell.find('div', class_='handicap-dots')
        strokes.append(1 if dots and '●' in dots.get_text() else 0)

    sum_front = tr.find('td', class_='sum_front')
    sum_back  = tr.find('td', class_='sum_back')
    net_td    = tr.find('td', class_='net')

    def safe_int(td):
        if td:
            try: return int(td.get_text(strip=True))
            except: return None
        return None

    front9  = safe_int(sum_front)
    back9   = safe_int(sum_back)
    gross   = (front9 + back9) if (front9 is not None and back9 is not None) else None
    net_val = safe_int(net_td) if net_td else (
        gross - handicap if gross and handicap is not None else None
    )

    holes_net = []
    if len(holes_gross) == 18 and len(strokes) == 18:
        holes_net = [g - s for g, s in zip(holes_gross, strokes)]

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
        "has_scores": bool(holes_gross and gross and gross > 0),
    }


def parse_score_row(tr):
    scores = []
    for td in tr.find_all('td'):
        cls_str = ' '.join(td.get('class', []))
        if any(x in cls_str for x in ['name', 'sum_front', 'sum_back', 'total', 'net', 'out_', 'in_']):
            continue
        try:
            scores.append(int(td.get_text(strip=True)))
        except:
            pass
    return scores[:18]


def parse_team_detail(html):
    soup = BeautifulSoup(html, 'html.parser')
    table = soup.find('table', class_='detail_table')
    if not table:
        return []

    rounds, current_round = [], None

    for tr in table.find_all('tr'):
        cls_str = ' '.join(tr.get('class', []))
        text    = tr.get_text(separator=' ', strip=True)

        if 'header_row' in cls_str:
            strong = tr.find('strong')
            if strong:
                if current_round is not None:
                    rounds.append(current_round)
                current_round = {
                    "date": strong.get_text(strip=True),
                    "players": [],
                    "team_net_per_hole": [],
                    "to_par_per_hole": [],
                }
            continue

        if current_round is None:
            continue

        if 'net-line' in cls_str or tr.get('data-net-name'):
            current_round["players"].append(parse_net_line_row(tr))
        elif 'Net Score' in text:
            current_round["team_net_per_hole"] = parse_score_row(tr)
        elif 'To Par' in text:
            current_round["to_par_per_hole"] = parse_score_row(tr)

    if current_round is not None:
        rounds.append(current_round)

    for r in rounds:
        r["completed"] = any(p["has_scores"] for p in r["players"])

    return rounds


def parse_standings_html(html):
    """Extract teams from a rendered v2tournaments standings page."""
    soup = BeautifulSoup(html, 'html.parser')
    teams = []
    for tr in soup.find_all('tr', class_=re.compile(r'aggregate-row')):
        agg_id    = tr.get('data-aggregate-id', '')
        team_name = tr.get('data-aggregate-name', '')

        pos_td   = tr.find('td', class_='pos')
        pos      = pos_td.get_text(strip=True) if pos_td else '?'

        score_td = tr.find('td', class_=re.compile(r'score'))
        to_par   = score_td.get_text(strip=True) if score_td else ''

        round_tds = tr.find_all('td', class_=re.compile(r'past_round_total'))
        r1 = round_tds[0].get_text(strip=True) if len(round_tds) > 0 else ''
        r2 = round_tds[1].get_text(strip=True) if len(round_tds) > 1 else ''

        total_td = tr.find('td', class_=re.compile(r'\btotal\b'))
        total    = total_td.get_text(strip=True) if total_td else ''

        teams.append({
            "pos": pos,
            "team_name": team_name,
            "aggregate_id": agg_id,
            "to_par": to_par,
            "R1": r1,
            "R2": r2,
            "total_net": total,
        })
    return teams


def derive_course_pars(net_holes, to_par_holes):
    if len(net_holes) == 18 and len(to_par_holes) == 18:
        return [n - t for n, t in zip(net_holes, to_par_holes)]
    return []


# ---------------------------------------------------------------------------
# Playwright: login + get flight HTML
# ---------------------------------------------------------------------------

async def get_flight_html_via_playwright():
    """
    Log in with GGID, click each Best Ball flight link,
    capture the rendered standings HTML for each flight.
    Returns: dict of {flight_name: html_string}, plus cookies for requests.
    """
    flight_html = {}
    cookies_for_requests = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        ctx = await browser.new_context(
            user_agent=HEADERS["User-Agent"]
        )
        page = await ctx.new_page()

        print(f"Navigating to {PAGE_URL}")
        await page.goto(PAGE_URL, wait_until="networkidle")

        # Handle GGID login if present
        ggid_input = await page.query_selector(
            "input[name='ggid'], input[placeholder*='GID'], input[placeholder*='ggid'], "
            "input[id*='ggid'], input[id*='GGID'], input[type='text'], input[type='password']"
        )
        if ggid_input:
            print(f"Entering GGID: {GGID}")
            await ggid_input.fill(GGID)
            submit = await page.query_selector("input[type='submit'], button[type='submit'], button")
            if submit:
                await submit.click()
                await page.wait_for_load_state("networkidle")

        # Get cookies to reuse in requests session
        raw_cookies = await ctx.cookies()
        cookies_for_requests = [{"name": c["name"], "value": c["value"]} for c in raw_cookies]

        # The results are in an iframe — switch to it
        await page.wait_for_selector("iframe", timeout=10000)
        frame = None
        for fr in page.frames:
            if "widgets/tournament_results" in fr.url or (fr.url != page.url and fr.url != "about:blank"):
                frame = fr
                break

        if frame is None:
            print("WARNING: could not find results iframe, using main page")
            frame = page

        # Find all Best Ball flight links
        flight_links = await frame.query_selector_all(
            f"a.expand-tournament[data-tournament-spec-id='{BEST_BALL_SPEC_ID}']"
        )

        if not flight_links:
            # Fallback: any expand-tournament links
            flight_links = await frame.query_selector_all("a.expand-tournament")

        print(f"Found {len(flight_links)} flight links")

        for link in flight_links:
            flight_name = (await link.inner_text()).strip()
            event_id    = await link.get_attribute("data-tournament-event-id")
            href        = await link.get_attribute("href") or ""
            print(f"  Clicking flight: {flight_name} (event {event_id})")

            await link.click()
            # Wait for the standings table to appear
            try:
                await frame.wait_for_selector("tr.aggregate-row", timeout=10000)
            except:
                print(f"  WARNING: no aggregate-row found after clicking {flight_name}")

            await asyncio.sleep(1)  # let any final rendering finish

            flight_html[flight_name] = await frame.content()
            print(f"  Captured HTML for {flight_name} ({len(flight_html[flight_name])} chars)")

        await browser.close()

    return flight_html, cookies_for_requests


# ---------------------------------------------------------------------------
# Main scrape flow
# ---------------------------------------------------------------------------

def scrape_with_cookies(aggregate_id, req_session):
    url  = f"{BASE_URL}/tournaments2/details/{aggregate_id}"
    resp = req_session.get(url)
    return parse_team_detail(resp.text) if resp.status_code == 200 else []


def process_flight(flight_name, html, req_session):
    teams = parse_standings_html(html)
    print(f"  {flight_name}: {len(teams)} teams")

    course_pars = []
    all_teams   = []

    for i, team in enumerate(teams):
        print(f"    [{i+1}/{len(teams)}] {team['team_name']}")
        rounds = scrape_with_cookies(team['aggregate_id'], req_session)

        if not course_pars:
            for r in rounds:
                if r['completed'] and len(r['team_net_per_hole']) == 18:
                    course_pars = derive_course_pars(r['team_net_per_hole'], r['to_par_per_hole'])
                    if course_pars:
                        print(f"      Derived pars: {course_pars}")
                    break

        rounds_out   = {}
        round_labels = []
        for r in reversed(rounds):
            if r['completed']:
                label = f"R{len([l for l in round_labels if 'inprog' not in l]) + 1}"
            else:
                label = f"R{len(round_labels) + 1}_inprog"
            round_labels.append(label)
            rounds_out[label] = r

        for label, r in rounds_out.items():
            for j, p in enumerate(r['players']):
                p['role'] = 'A' if j == 0 else 'B'

        all_teams.append({**team, "rounds": rounds_out})
        time.sleep(0.25)

    return {
        "teams": all_teams,
        "course_pars": course_pars,
        "course_par_total": sum(course_pars) if course_pars else 72,
    }


async def main():
    print("RBCC Deep Freeze 2026 - Best Ball Scraper")
    print("=" * 50)

    # Step 1: Use Playwright to get rendered flight HTML + auth cookies
    print("\nStep 1: Launching browser to load flight results...")
    flight_html, cookies = await get_flight_html_via_playwright()

    if not flight_html:
        print("ERROR: No flight HTML captured. Check the page/GGID.")
        return

    # Step 2: Build a requests session with the auth cookies
    req_session = requests.Session()
    req_session.headers.update(HEADERS)
    for c in cookies:
        req_session.cookies.set(c["name"], c["value"])

    # Step 3: For each flight, parse standings + fetch team details
    print("\nStep 2: Fetching team details...")
    output = {
        "tournament": "RBCC Deep Freeze 2026 - Best Ball",
        "course": "RBCC",
        "flights": {},
    }

    for flight_name, html in flight_html.items():
        print(f"\n--- Flight: {flight_name} ---")
        output["flights"][flight_name] = process_flight(flight_name, html, req_session)

    # Save JSON
    with open("tournament_data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print("\nSaved tournament_data.json")

    # Quick summary
    print("\n=== SUMMARY ===")
    for flight_name, fdata in output["flights"].items():
        teams = fdata["teams"]
        completed = sum(1 for t in teams for r in t["rounds"].values() if r.get("completed"))
        print(f"\n{flight_name} ({len(teams)} teams, {completed} completed rounds):")
        for t in teams[:5]:
            print(f"  {t['pos']:4s} | {t['team_name']:<35} | R1:{t['R1']:>4} | R2:{t['R2']:>4}")


if __name__ == "__main__":
    asyncio.run(main())
