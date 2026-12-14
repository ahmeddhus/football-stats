# football-stats

Ask a football stats question, get a blog-ready chart. Uses free data from
[Understat](https://understat.com) (no API key): xG, goals and shots for and against
every team, split by situation (open play, corners, indirect set pieces, direct free
kicks, penalties), for the Premier League, La Liga, Bundesliga, Serie A, Ligue 1 and RFPL.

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

# Goals scored from corners in La Liga 2024/25
python -m fstats xg --league La_liga --season 2024 --situation corners --side for --stat goals
```

Images go to `output/`; the command also prints the full ranked table as JSON.

| Option | Values |
|---|---|
| `--league` | `EPL`, `La_liga`, `Bundesliga`, `Serie_A`, `Ligue_1`, `RFPL` |
| `--season` | `current` (default) or the start year, e.g. `2025` for 2025/26 |
| `--situation` | `set_pieces` (corners + indirect + direct FKs), `set_pieces_incl_pens`, `corners`, `indirect_set_pieces`, `direct_free_kicks`, `penalties`, `open_play`, `non_penalty`, `all` |
| `--side` | `against` (conceded) or `for` (created) |
| `--stat` | `xG`, `goals`, `shots` |
| `--team` | team to highlight; nicknames like `Spurs`, `Man Utd` and `Wolves` work |
| `--per-match` | divide by matches played |
| `--theme` | `light` or `dark` |
| `--refresh` | skip the 6-hour cache |
| `--sample` | bundled **fake** data for testing (image is stamped "SAMPLE DATA") |

## Tests

```bash
python -m pytest -q
```

## Layout

```
fstats/sources/understat.py   fetch + cache Understat data
fstats/metrics.py             situations, grouping, ranking, team-name matching
fstats/charts.py              PNG rendering (light/dark)
fstats/cli.py                 `python -m fstats ...`
.claude/skills/football-stats the plain-English skill
```
