"""Command line entry point.

Example:
    python -m fstats xg --league EPL --situation set_pieces --side against --team Arsenal
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from . import charts, compare, metrics
from .leagues import LEAGUES, SOURCE_NAMES
from .sources import fotmob, understat

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "fixtures" / "sample_epl.json"


def slug(*parts) -> str:
    return re.sub(r"[^a-z0-9]+", "-", "-".join(str(p) for p in parts if p).lower()).strip("-")


def _fetch(src: str, league: dict, season: int, refresh: bool, cal: bool) -> list[dict]:
    if src == "understat":
        return understat.league_situations(league["understat"], season, refresh=refresh)
    return fotmob.league_situations(league["fotmob"], season, refresh=refresh, calendar=cal)


def load_seasons(a: argparse.Namespace, seasons: list[int], cal: bool
                 ) -> tuple[dict[int, list[dict]], str, list[str]]:
    """Load every season from ONE source (xG models differ between providers).

    Returns ({season: team stats}, source used, notes).
    """
    league = LEAGUES[a.league]
    if getattr(a, "sample", False):
        return {s: json.loads(SAMPLE.read_text()) for s in seasons}, "sample", []
    order = {"auto": ["understat", "fotmob"], "understat": ["understat"], "fotmob": ["fotmob"]}[a.source]
    notes, errors = [], []
    for src in order:
        if src == "understat" and not league["understat"]:
            errors.append(f"Understat does not cover {league['name']}.")
            continue
        try:
            data = {s: _fetch(src, league, s, a.refresh, cal) for s in seasons}
            if errors and a.source == "auto":
                notes.append(f"Used {SOURCE_NAMES[src]} because: " + " ".join(errors))
            return data, src, notes
        except understat.SourceUnavailable as e:
            errors.append(str(e))
    raise understat.SourceUnavailable(" ".join(errors))


def load_stats(a: argparse.Namespace, season: int, cal: bool) -> tuple[list[dict], str, list[str]]:
    data, src, notes = load_seasons(a, [season], cal)
    return data[season], src, notes


def resolve_season(a: argparse.Namespace, value: str | None, cal: bool) -> int:
    if value in (None, "current"):
        return metrics.current_season(calendar=cal)
    if value in ("last", "previous"):
        return metrics.current_season(calendar=cal) - 1
    return int(value)


def _emit(payload: dict, out: Path, notes: list[str]) -> int:
    payload["image"] = str(out)
    if notes:
        payload["notes"] = notes
    print(json.dumps(payload, indent=2))
    return 0


def _fail(msg: str) -> int:
    print(json.dumps({"error": msg}))
    return 2


def cmd_compare(a: argparse.Namespace) -> int:
    cal = bool(LEAGUES[a.league].get("calendar"))
    seasons = sorted({resolve_season(a, s, cal) for s in a.seasons})
    groups = [g.strip() for g in a.situations.split(",") if g.strip()]
    try:
        data, source, notes = load_seasons(a, seasons, cal)
        comp = compare.compare_team(data, league=a.league, team=a.team, groups=groups,
                                    side=a.side, stat=a.stat, source=source, calendar=cal)
    except understat.SourceUnavailable as e:
        return _fail(str(e))
    except ValueError as e:
        return _fail(str(e))
    out = Path(a.out) if a.out else ROOT / "output" / (slug(
        "compare", comp.team, a.league, *[metrics.season_label(s, cal) for s in seasons],
        a.stat, a.side, *groups, source, a.theme) + ".png")
    charts.render_compare(comp, out, theme=a.theme, title=a.title)
    return _emit(comp.to_dict(), out, notes)


def cmd_change(a: argparse.Namespace) -> int:
    cal = bool(LEAGUES[a.league].get("calendar"))
    after = resolve_season(a, a.to_season, cal)
    before = resolve_season(a, a.from_season, cal) if a.from_season else after - 1
    try:
        data, source, notes = load_seasons(a, [before, after], cal)
        ch = compare.change_table(data[before], data[after], league=a.league, group=a.situation,
                                  side=a.side, stat=a.stat, source=source, calendar=cal,
                                  season_before=before, season_after=after, team=a.team)
    except understat.SourceUnavailable as e:
        return _fail(str(e))
    except ValueError as e:
        return _fail(str(e) + " (teams not in the league both seasons are left out)")
    out = Path(a.out) if a.out else ROOT / "output" / (slug(
        "change", a.league, metrics.season_label(before, cal), metrics.season_label(after, cal),
        a.stat, a.side, a.situation, ch.focus, source, a.theme) + ".png")
    charts.render_change(ch, out, theme=a.theme, title=a.title)
    return _emit(ch.to_dict(), out, notes)


def cmd_xg(a: argparse.Namespace) -> int:
    cal = bool(LEAGUES[a.league].get("calendar"))
    season = resolve_season(a, a.season, cal)
    try:
        stats, source, notes = load_stats(a, season, cal)
    except understat.SourceUnavailable as e:
        print(json.dumps({"error": str(e)}))
        return 2
    try:
        res = metrics.build(stats, league=a.league, season=season, group=a.situation,
                            side=a.side, stat=a.stat, per_match=a.per_match,
                            team=a.team, sample=a.sample, source=source, calendar=cal)
    except ValueError as e:
        print(json.dumps({"error": str(e)}))
        return 2

    out = Path(a.out) if a.out else ROOT / "output" / (
        slug(a.league, metrics.season_label(season, cal), a.stat, a.side, a.situation,
             "per-match" if a.per_match else "", res.focus, source, a.theme)
        + ".png")
    charts.render(res, out, theme=a.theme, title=a.title)
    payload = res.to_dict()
    payload["image"] = str(out)
    if notes:
        payload["notes"] = notes
    if a.top:
        payload["table"] = payload["table"][: a.top]
    print(json.dumps(payload, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fstats", description="Free football stats -> images")
    sub = p.add_subparsers(dest="cmd", required=True)

    x = sub.add_parser("xg", help="xG / goals / shots by situation, for or against, as a ranked chart")
    x.add_argument("--league", default="EPL", choices=list(LEAGUES))
    x.add_argument("--season", default="current",
                   help="Start year (2026 = 2026/27; MLS uses the calendar year), 'current' or 'last'")
    x.add_argument("--source", default="auto", choices=["auto", "understat", "fotmob"],
                   help="auto = Understat if it covers the league and is up, else FotMob")
    x.add_argument("--situation", default="set_pieces", choices=list(metrics.GROUPS))
    x.add_argument("--side", default="against", choices=["for", "against"])
    x.add_argument("--stat", default="xG", choices=list(metrics.STATS))
    x.add_argument("--team", help="Team to highlight (nicknames like 'Spurs' work)")
    x.add_argument("--per-match", action="store_true", help="Divide by matches played")
    x.add_argument("--theme", default="light", choices=list(charts.THEMES))
    x.add_argument("--title", help="Custom chart title (default: generated from the question)")
    x.add_argument("--out", help="PNG path (default: output/<auto-name>.png)")
    x.add_argument("--top", type=int, help="Only print the top N rows in the JSON (chart keeps all)")
    x.add_argument("--refresh", action="store_true", help="Ignore the 6-hour cache")
    x.add_argument("--sample", action="store_true",
                   help="Use bundled fake data (for testing when Understat is down)")
    x.set_defaults(func=cmd_xg)

    c = sub.add_parser("compare", help="One team across seasons, per match, with league averages")
    c.add_argument("--team", required=True)
    c.add_argument("--seasons", nargs="+", default=["last", "current"],
                   help="Seasons to compare (start years, 'last', 'current'); default: last current")
    c.add_argument("--situations", default="corners,set_pieces",
                   help="Comma-separated situations, e.g. corners,set_pieces (default)")
    c.set_defaults(func=cmd_compare)

    d = sub.add_parser("change", help="Every team's per-match change between two seasons")
    d.add_argument("--situation", default="set_pieces", choices=list(metrics.GROUPS))
    d.add_argument("--from-season", help="Earlier season (default: the season before --to-season)")
    d.add_argument("--to-season", default="current", help="Later season (default: current)")
    d.add_argument("--team", help="Team to highlight")
    d.set_defaults(func=cmd_change)

    for q in (c, d):
        q.add_argument("--league", default="EPL", choices=list(LEAGUES))
        q.add_argument("--source", default="auto", choices=["auto", "understat", "fotmob"])
        q.add_argument("--side", default="against", choices=["for", "against"])
        q.add_argument("--stat", default="xG", choices=list(metrics.STATS))
        q.add_argument("--theme", default="light", choices=list(charts.THEMES))
        q.add_argument("--title", help="Custom chart title (default: generated from the question)")
        q.add_argument("--out", help="PNG path (default: output/<auto-name>.png)")
        q.add_argument("--refresh", action="store_true", help="Ignore the cache")
        q.add_argument("--sample", action="store_true", help="Use bundled fake data (testing)")

    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
