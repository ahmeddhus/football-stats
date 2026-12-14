"""Turn raw situation stats into a ranked table for one question."""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from datetime import date

# Understat situation keys, with readable labels.
SITUATIONS = {
    "FromCorner": "Corners",
    "SetPiece": "Indirect set pieces",
    "DirectFreekick": "Direct free kicks",
    "Penalty": "Penalties",
    "OpenPlay": "Open play",
}

# Named groups a question can ask for. Each lists its parts in stacking order.
GROUPS = {
    "set_pieces": ["FromCorner", "SetPiece", "DirectFreekick"],
    "set_pieces_incl_pens": ["FromCorner", "SetPiece", "DirectFreekick", "Penalty"],
    "corners": ["FromCorner"],
    "indirect_set_pieces": ["SetPiece"],
    "direct_free_kicks": ["DirectFreekick"],
    "penalties": ["Penalty"],
    "open_play": ["OpenPlay"],
    "non_penalty": ["OpenPlay", "FromCorner", "SetPiece", "DirectFreekick"],
    "all": ["OpenPlay", "FromCorner", "SetPiece", "DirectFreekick", "Penalty"],
}
GROUP_LABELS = {
    "set_pieces": "set pieces",
    "set_pieces_incl_pens": "set pieces (incl. penalties)",
    "corners": "corners",
    "indirect_set_pieces": "indirect set pieces",
    "direct_free_kicks": "direct free kicks",
    "penalties": "penalties",
    "open_play": "open play",
    "non_penalty": "non-penalty situations",
    "all": "all situations",
}
STATS = {"xG": "xG", "goals": "Goals", "shots": "Shots"}

# Common nicknames -> Understat titles.
ALIASES = {
    "man utd": "Manchester United", "man united": "Manchester United",
    "man city": "Manchester City", "spurs": "Tottenham", "tottenham hotspur": "Tottenham",
    "wolves": "Wolverhampton Wanderers", "forest": "Nottingham Forest",
    "nottm forest": "Nottingham Forest", "villa": "Aston Villa", "palace": "Crystal Palace",
    "newcastle united": "Newcastle United", "toon": "Newcastle United",
    "brighton & hove albion": "Brighton", "west ham united": "West Ham",
    "barca": "Barcelona", "atleti": "Atletico Madrid", "bayern": "Bayern Munich",
    "psg": "Paris Saint Germain", "inter milan": "Inter", "spurs fc": "Tottenham",
    "bournemouth": "AFC Bournemouth", "brighton": "Brighton & Hove Albion",
    "leeds": "Leeds United", "ahly": "Al Ahly", "zamalek": "Zamalek",
}


def current_season(today: date | None = None, calendar: bool = False) -> int:
    """Seasons are labelled by their starting year (2026 = 2026/27).

    Calendar-year leagues (e.g. MLS) just use the year.
    """
    today = today or date.today()
    if calendar:
        return today.year
    return today.year if today.month >= 7 else today.year - 1


def season_label(season: int, calendar: bool = False) -> str:
    return str(season) if calendar else f"{season}/{str(season + 1)[-2:]}"


def match_team(query: str, titles: list[str]) -> str:
    q = query.strip().lower()
    by_lower = {t.lower(): t for t in titles}
    if q in by_lower:
        return by_lower[q]
    if q in ALIASES:
        target = ALIASES[q].lower()
        if target in by_lower:
            return by_lower[target]
        q = target
    starts = [t for t in titles if t.lower().startswith(q) or q in t.lower()]
    if len(starts) == 1:
        return starts[0]
    close = difflib.get_close_matches(q, list(by_lower), n=1, cutoff=0.6)
    if close:
        return by_lower[close[0]]
    raise ValueError(f"No team matches '{query}'. Teams: {', '.join(sorted(titles))}")


@dataclass
class Row:
    team: str
    matches: int
    parts: dict[str, float]          # situation key -> value
    total: float = 0.0
    rank: int = 0

    def value(self, per_match: bool) -> float:
        return self.total / self.matches if per_match and self.matches else self.total


@dataclass
class Result:
    league: str
    season: int
    group: str
    side: str                        # "for" or "against"
    stat: str
    per_match: bool
    rows: list[Row] = field(default_factory=list)
    focus: str | None = None
    sample: bool = False
    source: str = "understat"
    calendar: bool = False

    @property
    def parts(self) -> list[str]:
        return GROUPS[self.group]

    def to_dict(self) -> dict:
        d = {
            "league": self.league, "season": season_label(self.season, self.calendar),
            "source": self.source, "situation": self.group,
            "side": self.side, "stat": self.stat, "per_match": self.per_match,
            "sample_data": self.sample,
            "table": [
                {"rank": r.rank, "team": r.team, "matches": r.matches,
                 "total": round(r.total, 2), "per_match": round(r.total / r.matches, 3) if r.matches else None,
                 "breakdown": {SITUATIONS[k]: round(v, 2) for k, v in r.parts.items()}}
                for r in self.rows
            ],
        }
        if self.focus:
            d["focus"] = next(x for x in d["table"] if x["team"] == self.focus)
        return d


def build(league_stats: list[dict], *, league: str, season: int, group: str = "set_pieces",
          side: str = "against", stat: str = "xG", per_match: bool = False,
          team: str | None = None, sample: bool = False, source: str = "understat",
          calendar: bool = False) -> Result:
    if group not in GROUPS:
        raise ValueError(f"Unknown situation '{group}'. Options: {', '.join(GROUPS)}")
    if side not in ("for", "against"):
        raise ValueError("side must be 'for' or 'against'")
    if stat not in STATS:
        raise ValueError(f"stat must be one of {', '.join(STATS)}")

    rows = []
    for t in league_stats:
        parts = {}
        for key in GROUPS[group]:
            s = t["situation"].get(key, {})
            src = s.get("against", {}) if side == "against" else s
            parts[key] = float(src.get(stat, 0) or 0)
        rows.append(Row(team=t["team"], matches=t["matches"], parts=parts, total=sum(parts.values())))

    # "Against" stats: lower is better, but we rank by the raw number so rank 1 = most.
    rows.sort(key=lambda r: r.value(per_match), reverse=True)
    for i, r in enumerate(rows, 1):
        r.rank = i

    focus = match_team(team, [r.team for r in rows]) if team else None
    return Result(league=league, season=season, group=group, side=side, stat=stat,
                  per_match=per_match, rows=rows, focus=focus, sample=sample,
                  source=source, calendar=calendar)
