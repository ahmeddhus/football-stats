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

from . import charts, metrics
from .leagues import LEAGUES, SOURCE_NAMES
from .sources import fotmob, understat

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "fixtures" / "sample_epl.json"


def slug(*parts) -> str:
    return re.sub(r"[^a-z0-9]+", "-", "-".join(str(p) for p in parts if p).lower()).strip("-")


def load_stats(a: argparse.Namespace, season: int, cal: bool) -> tuple[list[dict], str, list[str]]:
    """Return (team stats, source used, notes). Tries sources in order for --source auto."""
    league = LEAGUES[a.league]
    if a.sample:
        return json.loads(SAMPLE.read_text()), "sample", []
    order = {"auto": ["understat", "fotmob"], "understat": ["understat"], "fotmob": ["fotmob"]}[a.source]
    notes, errors = [], []
    for src in order:
        if src == "understat" and not league["understat"]:
            errors.append(f"Understat does not cover {league['name']}.")
            continue
        try:
            if src == "understat":
                stats = understat.league_situations(league["understat"], season, refresh=a.refresh)
            else:
                stats = fotmob.league_situations(league["fotmob"], season, refresh=a.refresh,
                                                 calendar=cal)
            if errors and a.source == "auto":
                notes.append(f"Used {SOURCE_NAMES[src]} because: " + " ".join(errors))
            return stats, src, notes
        except understat.SourceUnavailable as e:
            errors.append(str(e))
    raise understat.SourceUnavailable(" ".join(errors))


def cmd_xg(a: argparse.Namespace) -> int:
    cal = bool(LEAGUES[a.league].get("calendar"))
    season = (metrics.current_season(calendar=cal) if a.season in (None, "current")
              else int(a.season))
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
    charts.render(res, out, theme=a.theme)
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
                   help="Start year (2026 = 2026/27; MLS uses the calendar year) or 'current'")
    x.add_argument("--source", default="auto", choices=["auto", "understat", "fotmob"],
                   help="auto = Understat if it covers the league and is up, else FotMob")
    x.add_argument("--situation", default="set_pieces", choices=list(metrics.GROUPS))
    x.add_argument("--side", default="against", choices=["for", "against"])
    x.add_argument("--stat", default="xG", choices=list(metrics.STATS))
    x.add_argument("--team", help="Team to highlight (nicknames like 'Spurs' work)")
    x.add_argument("--per-match", action="store_true", help="Divide by matches played")
    x.add_argument("--theme", default="light", choices=list(charts.THEMES))
    x.add_argument("--out", help="PNG path (default: output/<auto-name>.png)")
    x.add_argument("--top", type=int, help="Only print the top N rows in the JSON (chart keeps all)")
    x.add_argument("--refresh", action="store_true", help="Ignore the 6-hour cache")
    x.add_argument("--sample", action="store_true",
                   help="Use bundled fake data (for testing when Understat is down)")
    x.set_defaults(func=cmd_xg)

    a = p.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
