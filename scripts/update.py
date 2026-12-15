"""Daily scanner: finds football matches that pass the 4 Over 1.5 filters.
Uses API-Football (api-sports.io). Writes data.json for the website."""
import os, sys, json, math, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

KEY = os.environ.get("API_FOOTBALL_KEY", "")
BASE = "https://v3.football.api-sports.io"
MAX_CALLS = int(os.environ.get("MAX_CALLS", "95"))   # free plan = 100/day
DAYS = int(os.environ.get("DAYS", "2"))              # today + tomorrow
TOP_N = 5

# ---- your filters -------------------------------------------------
MIN_AVG = 1.0      # 1. each team averages >= 1.0 goals scored per game
MIN_H2H = 0.80     # 2. >= 80% of last-5 meetings had over 1.5 goals
MIN_SCORED = 3     # 3. each team scored in >= 3 of the last 5 meetings
MIN_EDGE = 0.0     # 4. probability * odds - 1 must be above this

# League IDs (API-Football). Earlier in the list = checked first.
LEAGUES = [39, 140, 135, 78, 61, 2, 3, 848, 40, 88, 94, 144, 179, 203, 197,
           41, 42, 136, 79, 141, 62, 207, 218, 119, 113, 103, 106, 345,
           71, 128, 253, 262, 98, 292, 188, 307, 45, 48, 143, 137, 81]

calls = 0
class Budget(Exception): pass

def api(path, **params):
    global calls
    if calls >= MAX_CALLS:
        raise Budget()
    calls += 1
    url = BASE + "/" + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"x-apisports-key": KEY})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    errs = data.get("errors")
    if errs:
        print("API error on", path, params, errs)
        return []
    return data.get("response", [])

def poisson_over15(lam):
    return 1 - math.exp(-lam) * (1 + lam)

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def analyse(fx):
    """Return a result dict if the match passes filters 1-3, else None."""
    fid = fx["fixture"]["id"]
    home, away = fx["teams"]["home"], fx["teams"]["away"]
    res = api("predictions", fixture=fid)
    if not res:
        return None
    p = res[0]
    ha = num(p["teams"]["home"]["league"]["goals"]["for"]["average"]["total"])
    aa = num(p["teams"]["away"]["league"]["goals"]["for"]["average"]["total"])
    if ha is None or aa is None or ha < MIN_AVG or aa < MIN_AVG:
        return None
    # last 5 finished meetings, newest first
    h2h = [m for m in p.get("h2h", []) if m["goals"]["home"] is not None]
    h2h.sort(key=lambda m: m["fixture"]["date"], reverse=True)
    h2h = h2h[:5]
    n = len(h2h)
    if n < 3:
        return None
    scores = []   # from the current home team's point of view
    for m in h2h:
        gh, ga = m["goals"]["home"], m["goals"]["away"]
        if m["teams"]["home"]["id"] != home["id"]:
            gh, ga = ga, gh
        scores.append((gh, ga))
    over = sum(1 for a, b in scores if a + b >= 2) / n
    need = MIN_SCORED if n >= 5 else max(2, math.ceil(0.6 * n))
    hs = sum(1 for a, b in scores if a > 0)
    as_ = sum(1 for a, b in scores if b > 0)
    if over < MIN_H2H or hs < need or as_ < need:
        return None
    prob = 0.5 * over + 0.5 * poisson_over15(ha + aa)
    return {
        "league": fx["league"]["name"], "country": fx["league"]["country"],
        "home": home["name"], "away": away["name"],
        "kickoff": fx["fixture"]["date"], "fixture_id": fid,
        "h2h_over_pct": round(over * 100), "h2h_scores": [f"{a}-{b}" for a, b in scores],
        "avg_home": ha, "avg_away": aa, "prob": round(prob, 3),
        "odds": None, "edge": None, "status": "no_odds",
    }

def add_odds(r):
    res = api("odds", fixture=r["fixture_id"], bet=5)   # bet 5 = Goals Over/Under
    best = None
    for item in res:
        for bk in item.get("bookmakers", []):
            for bet in bk.get("bets", []):
                for v in bet.get("values", []):
                    if str(v.get("value")).strip() == "Over 1.5":
                        o = num(v.get("odd"))
                        if o and (best is None or o > best):
                            best = o
    if best:
        r["odds"] = best
        r["edge"] = round(r["prob"] * best - 1, 3)
        r["status"] = "value" if r["edge"] > MIN_EDGE else "no_edge"

def main():
    if not KEY:
        sys.exit("Missing API_FOOTBALL_KEY")
    today = datetime.now(timezone.utc).date()
    passed, checked = [], 0
    rank = {lid: i for i, lid in enumerate(LEAGUES)}
    try:
        for d in range(DAYS):
            day = (today + timedelta(days=d)).isoformat()
            fixtures = [f for f in api("fixtures", date=day)
                        if f["league"]["id"] in rank and f["fixture"]["status"]["short"] == "NS"]
            fixtures.sort(key=lambda f: (rank[f["league"]["id"]], f["fixture"]["date"]))
            for fx in fixtures:
                checked += 1
                r = analyse(fx)
                if r:
                    add_odds(r)
                    passed.append(r)
    except Budget:
        print("Request budget reached; stopping early.")
    value = sorted([r for r in passed if r["status"] == "value"], key=lambda r: -r["edge"])
    rest = sorted([r for r in passed if r["status"] != "value"], key=lambda r: -r["prob"])
    ordered = value + rest
    out = {
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "checked": checked, "calls_used": calls,
        "top": ordered[:TOP_N], "more": ordered[TOP_N:],
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"Checked {checked} matches, {len(passed)} passed filters 1-3, {len(value)} with positive edge, {calls} API calls.")

if __name__ == "__main__":
    main()
