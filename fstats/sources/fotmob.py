"""FotMob data source (free, no API key) - used as the fallback for Understat.

FotMob's public pages embed their data as JSON (`__NEXT_DATA__`). We read:
  * the league fixtures page   -> every finished match of a season
  * each finished match page   -> the shot map: one row per shot with Opta xG,
                                  the shooting team and the situation
and add the shots up per team, for and against, by situation.

Finished matches never change, so each one is cached on disk forever; only new
matches are downloaded on later runs.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

from .understat import SourceUnavailable

BASE = "https://www.fotmob.com"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    ),
    "Accept-Language": "en-GB,en;q=0.9",
}
CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache" / "fotmob"
FIXTURES_TTL_SECONDS = 3600
REQUEST_DELAY_SECONDS = 0.4

# FotMob situation -> the situation keys used across this project.
SITUATION_MAP = {
    "RegularPlay": "OpenPlay",
    "FastBreak": "OpenPlay",
    "IndividualPlay": "OpenPlay",
    "FromCorner": "FromCorner",
    "SetPiece": "SetPiece",
    "ThrowInSetPiece": "SetPiece",
    "FreeKick": "DirectFreekick",
    "Penalty": "Penalty",
}
KEYS = ["OpenPlay", "FromCorner", "SetPiece", "DirectFreekick", "Penalty"]


def next_data(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise SourceUnavailable("FotMob page had no embedded data (layout may have changed).")
    return json.loads(m.group(1))["props"]["pageProps"]


def _get_page(session: requests.Session, path: str) -> dict:
    url = BASE + path
    try:
        r = session.get(url, headers=HEADERS, timeout=30)
    except requests.RequestException as e:
        raise SourceUnavailable(f"Could not reach FotMob: {e}") from e
    if not r.ok:
        raise SourceUnavailable(f"FotMob returned HTTP {r.status_code} for {url}")
    return next_data(r.text)


def season_param(season: int, calendar: bool = False) -> str:
    return str(season) if calendar else f"{season}/{season + 1}"


def finished_matches(league_id: int, season: int, refresh: bool = False,
                     session: requests.Session | None = None, calendar: bool = False) -> list[dict]:
    """[{"id", "pageUrl", "home", "away"}] for every finished match of the season."""
    path = CACHE_DIR / f"league_{league_id}_{season}.json"
    if not refresh and path.exists() and time.time() - path.stat().st_mtime < FIXTURES_TTL_SECONDS:
        return json.loads(path.read_text())
    session = session or requests.Session()
    pp = _get_page(session, f"/leagues/{league_id}/fixtures/x?season={quote(season_param(season, calendar))}")
    selected = (pp.get("details") or {}).get("selectedSeason")
    if selected and selected != season_param(season, calendar):
        raise SourceUnavailable(f"FotMob has no {season_param(season, calendar)} season for league {league_id} "
                                f"(it returned {selected}).")
    out = [
        {"id": str(m["id"]), "pageUrl": m["pageUrl"].split("#")[0] + f"#{m['id']}",
         "home": m["home"], "away": m["away"]}
        for m in (pp.get("fixtures") or {}).get("allMatches", [])
        if (m.get("status") or {}).get("finished") and not (m.get("status") or {}).get("cancelled")
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out))
    return out


def match_shots(match: dict, session: requests.Session) -> dict:
    """Shots of one finished match: {"home", "away", "shots": [{team, xg, goal, situation}]}."""
    path = CACHE_DIR / "matches" / f"{match['id']}.json"
    if path.exists():
        return json.loads(path.read_text())
    # /match/<id> serves exactly that match; the slug URLs in fixtures point at a
    # team pairing and can return a different meeting of the same two teams.
    pp = _get_page(session, f"/match/{match['id']}")
    general = pp.get("general") or {}
    if str(general.get("matchId")) != match["id"]:
        raise SourceUnavailable(f"FotMob served the wrong match for match {match['id']}.")
    shotmap = (pp.get("content") or {}).get("shotmap") or {}
    shots = [
        {
            "team": s["teamId"],
            "xg": float(s.get("expectedGoals") or 0),
            "goal": s.get("eventType") == "Goal",
            "situation": s.get("situation"),
        }
        for s in shotmap.get("shots") or []
        if not s.get("isOwnGoal")
    ]
    data = {
        "home": {"id": general["homeTeam"]["id"], "name": general["homeTeam"]["name"]},
        "away": {"id": general["awayTeam"]["id"], "name": general["awayTeam"]["name"]},
        "has_shotmap": bool(shotmap.get("shots")),
        "shots": shots,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    time.sleep(REQUEST_DELAY_SECONDS)
    return data


def _empty() -> dict:
    return {k: {"shots": 0, "goals": 0, "xG": 0.0, "against": {"shots": 0, "goals": 0, "xG": 0.0}}
            for k in KEYS}


def aggregate(matches: list[dict]) -> list[dict]:
    """Turn per-match shots into the same per-team structure Understat gives."""
    teams: dict[int, dict] = {}
    for m in matches:
        if not m.get("has_shotmap"):
            continue
        ids = {m["home"]["id"]: m["away"]["id"], m["away"]["id"]: m["home"]["id"]}
        for side in ("home", "away"):
            t = teams.setdefault(m[side]["id"], {"team": m[side]["name"], "matches": 0,
                                                 "situation": _empty()})
            t["matches"] += 1
        for s in m["shots"]:
            key = SITUATION_MAP.get(s["situation"], "OpenPlay")
            shooter = teams[s["team"]]["situation"][key]
            conceder = teams[ids[s["team"]]]["situation"][key]["against"]
            for bucket in (shooter, conceder):
                bucket["shots"] += 1
                bucket["xG"] += s["xg"]
                bucket["goals"] += int(s["goal"])
    return sorted(teams.values(), key=lambda t: t["team"])


def league_situations(league_id: int, season: int, refresh: bool = False,
                      calendar: bool = False) -> list[dict]:
    session = requests.Session()
    matches = finished_matches(league_id, season, refresh=refresh, session=session,
                               calendar=calendar)
    if not matches:
        raise SourceUnavailable(f"No finished matches on FotMob for league {league_id} "
                                f"{season_param(season, calendar)}.")
    todo = [m for m in matches if not (CACHE_DIR / "matches" / f"{m['id']}.json").exists()]
    if todo:
        print(f"FotMob: downloading {len(todo)} new match(es)...", file=sys.stderr)
    shots = []
    for m in matches:
        shots.append(match_shots(m, session))
    stats = aggregate(shots)
    missing = sum(1 for s in shots if not s["has_shotmap"])
    if missing:
        print(f"FotMob: {missing} match(es) had no shot map and were skipped.", file=sys.stderr)
    return stats
