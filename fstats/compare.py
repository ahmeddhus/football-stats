"""Season-vs-season views: one team across seasons, and every team's change."""

from __future__ import annotations

from dataclasses import dataclass, field

from .metrics import GROUPS, match_team


def per_match(team: dict, group: str, side: str, stat: str) -> float:
    total = 0.0
    for key in GROUPS[group]:
        s = team["situation"].get(key, {})
        src = s.get("against", {}) if side == "against" else s
        total += float(src.get(stat, 0) or 0)
    return total / team["matches"] if team["matches"] else 0.0


def league_average(stats: list[dict], group: str, side: str, stat: str) -> float:
    vals = [per_match(t, group, side, stat) for t in stats if t["matches"]]
    return sum(vals) / len(vals) if vals else 0.0


def rank_of(stats: list[dict], team: str, group: str, side: str, stat: str) -> int:
    """1 = the most of the league."""
    order = sorted(stats, key=lambda t: per_match(t, group, side, stat), reverse=True)
    return [t["team"] for t in order].index(team) + 1


@dataclass
class TeamSeason:
    season: int
    team: str
    matches: int
    values: dict[str, float]        # group -> per-match value
    averages: dict[str, float]      # group -> league average per match
    ranks: dict[str, int]           # group -> rank (1 = most)
    teams: int


@dataclass
class Comparison:
    league: str
    team: str
    groups: list[str]
    side: str
    stat: str
    source: str
    calendar: bool
    seasons: list[TeamSeason] = field(default_factory=list)

    def to_dict(self) -> dict:
        from .metrics import season_label
        return {
            "league": self.league, "team": self.team, "side": self.side, "stat": self.stat,
            "source": self.source, "per_match": True,
            "seasons": [
                {"season": season_label(s.season, self.calendar), "matches": s.matches,
                 "teams": s.teams,
                 "situations": {g: {"per_match": round(s.values[g], 3),
                                    "league_average": round(s.averages[g], 3),
                                    "rank": s.ranks[g]} for g in self.groups}}
                for s in self.seasons
            ],
        }


def compare_team(by_season: dict[int, list[dict]], *, league: str, team: str, groups: list[str],
                 side: str, stat: str, source: str, calendar: bool) -> Comparison:
    for g in groups:
        if g not in GROUPS:
            raise ValueError(f"Unknown situation '{g}'. Options: {', '.join(GROUPS)}")
    comp = Comparison(league=league, team="", groups=groups, side=side, stat=stat,
                      source=source, calendar=calendar)
    for season in sorted(by_season):
        stats = by_season[season]
        name = match_team(team, [t["team"] for t in stats])
        t = next(x for x in stats if x["team"] == name)
        comp.team = comp.team or name
        comp.seasons.append(TeamSeason(
            season=season, team=name, matches=t["matches"], teams=len(stats),
            values={g: per_match(t, g, side, stat) for g in groups},
            averages={g: league_average(stats, g, side, stat) for g in groups},
            ranks={g: rank_of(stats, name, g, side, stat) for g in groups},
        ))
    return comp


@dataclass
class Change:
    league: str
    group: str
    side: str
    stat: str
    source: str
    calendar: bool
    before: int
    after: int
    rows: list[tuple[str, float, float, float]] = field(default_factory=list)  # team, before, after, change
    focus: str | None = None
    left_out: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        from .metrics import season_label
        d = {
            "league": self.league, "situation": self.group, "side": self.side, "stat": self.stat,
            "source": self.source, "per_match": True,
            "from_season": season_label(self.before, self.calendar),
            "to_season": season_label(self.after, self.calendar),
            "table": [{"rank": i, "team": t, "before": round(b, 3), "after": round(a, 3),
                       "change": round(c, 3)}
                      for i, (t, b, a, c) in enumerate(self.rows, 1)],
            "not_in_both_seasons": self.left_out,
        }
        if self.focus:
            d["focus"] = next(x for x in d["table"] if x["team"] == self.focus)
        return d


def change_table(before: list[dict], after: list[dict], *, league: str, group: str, side: str,
                 stat: str, source: str, calendar: bool, season_before: int, season_after: int,
                 team: str | None = None) -> Change:
    if group not in GROUPS:
        raise ValueError(f"Unknown situation '{group}'. Options: {', '.join(GROUPS)}")
    prev = {t["team"]: t for t in before}
    rows, left_out = [], []
    for t in after:
        if t["team"] not in prev:
            left_out.append(t["team"])
            continue
        b = per_match(prev[t["team"]], group, side, stat)
        a = per_match(t, group, side, stat)
        rows.append((t["team"], b, a, a - b))
    if not rows:
        raise ValueError("No team appears in both seasons.")
    rows.sort(key=lambda r: r[3], reverse=True)
    focus = match_team(team, [r[0] for r in rows]) if team else None
    return Change(league=league, group=group, side=side, stat=stat, source=source,
                  calendar=calendar, before=season_before, after=season_after, rows=rows,
                  focus=focus, left_out=sorted(left_out))
