# football-stats

Ask a football stats question, get a blog-ready chart: xG, goals and shots for and
against every team, split by situation (open play, corners, indirect set pieces,
direct free kicks, penalties). Free data, no API keys:

- **[Understat](https://understat.com)**: Premier League, La Liga, Bundesliga, Serie A, Ligue 1, RFPL.
- **[FotMob](https://www.fotmob.com)** (Opta xG, summed from each match's shot map): the
  fallback when Understat is down, and the source for the Championship, Eredivisie,
  Liga Portugal, Saudi Pro League, Egyptian Premier League, MLS, Champions League and
  Europa League.

The first FotMob run for a league-season downloads every finished match once (a
few minutes); after that only new matches are fetched. The two providers use
different xG models, so the chart footer always names the source.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Ask in plain English (Claude Code skill)

Open the repo in Claude Code and ask, e.g.:

> Find me the xG each team conceded from set pieces in the Premier League this season

The `football-stats` skill (`.claude/skills/football-stats/SKILL.md`) turns the question
into a command, runs it and shows you the image plus a short summary.

## Or run the command yourself

```bash
# xG conceded from set pieces, Premier League, this season
python -m fstats xg --league EPL --situation set_pieces --side against

# Highlight one team, per match, dark theme
python -m fstats xg --team Arsenal --per-match --theme dark

# Egyptian Premier League (FotMob)
python -m fstats xg --league Egyptian_Premier_League --team "Al Ahly"

# Goals scored from corners in La Liga 2024/25
python -m fstats xg --league La_liga --season 2024 --situation corners --side for --stat goals
```

Images go to `output/`; the command also prints the full ranked table as JSON.

### Compare seasons

```bash
# One team, last season vs this season, per match, with league averages and ranks
python -m fstats compare --team Arsenal --situations corners,set_pieces

# Every team's change between two seasons (per match), one team highlighted
python -m fstats change --situation corners --team Arsenal
```

`compare` takes `--seasons` (default `last current`, or start years) and `--situations`
(comma-separated). `change` takes `--situation`, `--to-season` (default `current`) and
`--from-season` (default: the season before); teams not in the league both seasons are
left out and listed. Both always use one source for every season, because Understat and
FotMob xG aren't comparable.

| Option | Values |
|---|---|
| `--league` | `EPL`, `La_liga`, `Bundesliga`, `Serie_A`, `Ligue_1`, `RFPL`, `Championship`, `Eredivisie`, `Primeira_Liga`, `Saudi_Pro_League`, `Egyptian_Premier_League`, `MLS`, `Champions_League`, `Europa_League` |
| `--source` | `auto` (default: Understat, else FotMob), `understat`, `fotmob` |
| `--season` | `current` (default), `last`, or the start year, e.g. `2025` for 2025/26 |
| `--situation` | `set_pieces` (corners + indirect + direct FKs), `set_pieces_incl_pens`, `corners`, `indirect_set_pieces`, `direct_free_kicks`, `penalties`, `open_play`, `non_penalty`, `all` |
| `--side` | `against` (conceded) or `for` (created) |
| `--stat` | `xG`, `goals`, `shots` |
| `--team` | team to highlight; nicknames like `Spurs`, `Man Utd` and `Wolves` work |
| `--per-match` | divide by matches played |
| `--theme` | `light` or `dark` |
| `--title` | custom chart title (every command) |
| `--refresh` | skip the 6-hour cache |
| `--sample` | bundled **fake** data for testing (image is stamped "SAMPLE DATA") |

## Tests

```bash
python -m pytest -q
```

## Layout

```
fstats/leagues.py             leagues and which source covers each
fstats/sources/understat.py   fetch + cache Understat data
fstats/sources/fotmob.py      fetch + cache FotMob shot maps, add them up per team
fstats/metrics.py             situations, grouping, ranking, team-name matching
fstats/compare.py             season comparison and season-to-season change
fstats/charts.py              PNG rendering (light/dark)
fstats/cli.py                 `python -m fstats ...`
.claude/skills/football-stats the plain-English skill
```

## Data sources and license

The code is MIT-licensed (see [LICENSE](LICENSE)). The data is not: every number comes
from [Understat](https://understat.com) or [FotMob](https://www.fotmob.com) and belongs to
them (FotMob's xG is supplied by Opta). This project is not affiliated with or endorsed by
either site. Use it for personal, non-commercial analysis, keep requests light (it caches
for 6 hours and only fetches new matches), credit the source on anything you publish (the
chart footer already does), and follow each site's terms of use. The test fixture in
`tests/fixtures/` is fake data.
