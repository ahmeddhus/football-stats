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
from .sources import understat

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests" / "fixtures" / "sample_epl.json"


def slug(*parts) -> str:
    return re.sub(r"[^a-z0-9]+", "-", "-".join(str(p) for p in parts if p).lower()).strip("-")


def cmd_xg(a: argparse.Namespace) -> int:
    season = metrics.current_season() if a.season in (None, "current") else int(a.season)
    if a.sample:
        stats = json.loads(SAMPLE.read_text())
    else:
        try:
            stats = understat.league_situations(a.league, season, refresh=a.refresh)
        except understat.SourceUnavailable as e:
            print(json.dumps({"error": str(e)}))
            return 2
    try:
        res = metrics.build(stats, league=a.league, season=season, group=a.situation,
                            side=a.side, stat=a.stat, per_match=a.per_match,
                            team=a.team, sample=a.sample)
    except ValueError as e:
        print(json.dumps({"error": str(e)}))
        return 2

    out = Path(a.out) if a.out else ROOT / "output" / (
        slug(a.league, metrics.season_label(season), a.stat, a.side, a.situation,
             "per-match" if a.per_match else "", res.focus, "sample" if a.sample else "", a.theme)
        + ".png")
    charts.render(res, out, theme=a.theme)
    payload = res.to_dict()
    payload["image"] = str(out)
    if a.top:
        payload["table"] = payload["table"][: a.top]
    print(json.dumps(payload, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fstats", description="Free football stats -> images")
    sub = p.add_subparsers(dest="cmd", required=True)

    x = sub.add_parser("xg", help="xG / goals / shots by situation, for or against, as a ranked chart")
    x.add_argument("--league", default="EPL", choices=list(understat.LEAGUES))
    x.add_argument("--season", default="current",
                   help="Start year (2026 = 2026/27) or 'current'")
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
