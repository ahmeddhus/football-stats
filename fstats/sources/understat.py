"""Understat data source (free, no API key).

Understat publishes xG for the top European leagues, broken down by shot
situation (open play, corners, set pieces, direct free kicks, penalties)
for and against every team.

Two formats are supported because Understat has served both:
  * JSON endpoints:  /getLeagueData/<league>/<season>, /getTeamData/<team>/<season>
  * HTML pages with embedded `var teamsData = JSON.parse('...')` blobs.
Responses are cached on disk so repeated questions don't hit the site.
"""

from __future__ import annotations

import codecs
import json
import re
import time
from pathlib import Path

import requests

BASE = "https://understat.com"
LEAGUES = {
    "EPL": "Premier League",
    "La_liga": "La Liga",
    "Bundesliga": "Bundesliga",
    "Serie_A": "Serie A",
    "Ligue_1": "Ligue 1",
    "RFPL": "Russian Premier League",
}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
    ),
    "X-Requested-With": "XMLHttpRequest",
}
CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache" / "understat"
CACHE_TTL_SECONDS = 6 * 3600


class SourceUnavailable(RuntimeError):
    """Raised when Understat can't be reached or returns no usable data."""


def _cache_path(*parts: str) -> Path:
    return CACHE_DIR.joinpath(*parts)


def _read_cache(path: Path, max_age: float) -> dict | None:
    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        return json.loads(path.read_text())
    return None


def _write_cache(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def extract_embedded(html: str, var_name: str) -> dict | list | None:
    """Pull `var <name> = JSON.parse('<hex-escaped json>')` out of a page."""
    m = re.search(rf"var\s+{var_name}\s*=\s*JSON\.parse\('(.*?)'\)", html, re.S)
    if not m:
        return None
    raw = codecs.decode(m.group(1), "unicode_escape")
    return json.loads(raw)


def _get(session: requests.Session, url: str, referer: str) -> requests.Response:
    try:
        r = session.get(url, headers={**HEADERS, "Referer": referer}, timeout=30)
    except requests.RequestException as e:
        raise SourceUnavailable(f"Could not reach Understat: {e}") from e
    return r


def _fetch(session, api_url: str, page_url: str, var_name: str):
    """Try the JSON endpoint, then fall back to the embedded-variable page."""
    r = _get(session, api_url, page_url)
    if r.ok:
        try:
            return r.json()
        except ValueError:
            pass
    r = _get(session, page_url, BASE)
    if r.ok:
        data = extract_embedded(r.text, var_name)
        if data is not None:
            return {"__embedded__": data}
    if "come back soon" in r.text.lower():
        raise SourceUnavailable(
            "Understat is showing its maintenance page ('We will come back soon'). "
            "Try again later."
        )
    raise SourceUnavailable(f"Understat returned no data for {page_url} (HTTP {r.status_code}).")


def team_slug(title: str) -> str:
    return title.replace(" ", "_")


def league_teams(league: str, season: int, refresh: bool = False,
                 session: requests.Session | None = None) -> dict:
    """Return {team_id: {"id", "title", "history": [per-match rows]}}."""
    path = _cache_path(f"{league}_{season}", "league.json")
    if not refresh and (cached := _read_cache(path, CACHE_TTL_SECONDS)):
        return cached
    session = session or requests.Session()
    data = _fetch(
        session,
        f"{BASE}/getLeagueData/{league}/{season}",
        f"{BASE}/league/{league}/{season}",
        "teamsData",
    )
    teams = data["__embedded__"] if "__embedded__" in data else data.get("teams")
    if not teams:
        raise SourceUnavailable(f"No teams found for {league} {season}.")
    _write_cache(path, teams)
    return teams


def team_situations(team_title: str, season: int, league: str, refresh: bool = False,
                    session: requests.Session | None = None) -> dict:
    """Return Understat's situation block for one team:
    {"OpenPlay": {"shots", "goals", "xG", "against": {"shots", "goals", "xG"}}, ...}
    """
    path = _cache_path(f"{league}_{season}", "teams", f"{team_slug(team_title)}.json")
    if not refresh and (cached := _read_cache(path, CACHE_TTL_SECONDS)):
        return cached
    session = session or requests.Session()
    slug = team_slug(team_title)
    data = _fetch(
        session,
        f"{BASE}/getTeamData/{slug}/{season}",
        f"{BASE}/team/{slug}/{season}",
        "statisticsData",
    )
    stats = data["__embedded__"] if "__embedded__" in data else data.get("statistics")
    situation = (stats or {}).get("situation")
    if not situation:
        raise SourceUnavailable(f"No situation stats for {team_title} {season}.")
    _write_cache(path, situation)
    return situation


def league_situations(league: str, season: int, refresh: bool = False) -> list[dict]:
    """Situation stats for every team in a league-season.

    Returns [{"team", "matches", "situation"}].
    """
    session = requests.Session()
    teams = league_teams(league, season, refresh=refresh, session=session)
    out = []
    for t in teams.values():
        title = t["title"]
        out.append({
            "team": title,
            "matches": len(t.get("history", [])),
            "situation": team_situations(title, season, league, refresh=refresh, session=session),
        })
    return out
