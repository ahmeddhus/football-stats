---
name: football-stats
description: Answer football (soccer) statistics questions with a blog-ready image. Use whenever the user asks for xG, goals or shots for or against teams, broken down by situation (set pieces, corners, free kicks, penalties, open play), in the Premier League, Championship, La Liga, Bundesliga, Serie A, Ligue 1, Eredivisie, Liga Portugal, Russian, Saudi or Egyptian Premier League, MLS, Champions League or Europa League, e.g. "find the xG each team conceded from set pieces in the Premier League this season".
---

# Football stats -> image

This repo answers a stats question by running one command that fetches free data,
ranks every team in the league, and saves a PNG chart.

Two free sources, chosen automatically (`--source auto`, the default):
1. **Understat** (its own xG model) for the leagues it covers, when it is up.
2. **FotMob** (Opta xG, added up from every match's shot map) as the fallback, and
   for every league Understat doesn't cover. The first run of a league-season
   downloads each finished match once (about 1-2 s per match, so a few minutes);
   later runs only fetch new matches.

The two providers use different xG models, so their numbers differ a little.
The chart footer and the JSON `source` field say which one was used.

## 1. Translate the question into options

| Question says | Option |
|---|---|
| Premier League / PL / EPL | `--league EPL` |
| La Liga | `--league La_liga` |
| Bundesliga | `--league Bundesliga` |
| Serie A | `--league Serie_A` |
| Ligue 1 | `--league Ligue_1` |
| Russian league | `--league RFPL` |
| Championship | `--league Championship` |
| Eredivisie | `--league Eredivisie` |
| Portuguese league | `--league Primeira_Liga` |
| Saudi league | `--league Saudi_Pro_League` |
| Egyptian league | `--league Egyptian_Premier_League` |
| MLS | `--league MLS` (seasons are calendar years: `--season 2026`) |
| Champions League | `--league Champions_League` |
| Europa League | `--league Europa_League` |
| "Understat numbers" / "FotMob numbers" | `--source understat` / `--source fotmob` |
| "this season" or no season | `--season current` |
| "last season" | `--season <current start year - 1>` (2026/27 is `2026`) |
| a named season, e.g. 2024/25 | `--season 2024` |
| conceded / allowed / against / faced | `--side against` |
| created / generated / for / scored | `--side for` |
| xG / expected goals | `--stat xG` |
| goals | `--stat goals` |
| shots | `--stat shots` |
| set pieces / dead balls | `--situation set_pieces` (corners + indirect set pieces + direct free kicks; no penalties) |
| set pieces including penalties | `--situation set_pieces_incl_pens` |
| corners | `--situation corners` |
| free kicks (shots straight from a free kick) | `--situation direct_free_kicks` |
| indirect free kicks / other set pieces | `--situation indirect_set_pieces` (on FotMob this includes throw-in set pieces) |
| penalties | `--situation penalties` |
| open play | `--situation open_play` |
| non-penalty xG | `--situation non_penalty` |
| everything / total | `--situation all` |
| per game / per 90 / per match | `--per-match` |
| one team is named ("how did Arsenal...") | `--team "<name>"` (nicknames like Spurs, Man Utd, Wolves work); it is highlighted |
| dark image / dark mode | `--theme dark` |
| a specific title for the image | `--title "<their exact words>"` (works with every command) |

If the question is ambiguous (e.g. "free kicks" could mean direct or all set
pieces), pick the most likely option and say which one you used.

## 2. Pick the command

| The question asks for | Command |
|---|---|
| a ranking of every team in one season ("which team conceded the most...") | `xg` |
| one team this season vs last season (or any seasons) | `compare --team <team>` |
| how every team changed between two seasons ("who got worse at corners?") | `change` |

`compare` options: `--seasons last current` (default; or start years like `2024 2025 2026`),
`--situations corners,set_pieces` (default; comma-separated situation names from the
table above), plus `--league --side --stat --theme --source`. Values are always per
match, and the chart shows the league average and the team's rank in each season.

`change` options: `--situation` (one), `--to-season current` and `--from-season`
(default: the season before), `--team` to highlight, plus `--league --side --stat
--theme --source`. Values are per match; teams not in the league both seasons
(promoted/relegated) are left out and listed. Red = worse, blue = better.

Both seasons are always taken from the same source, because Understat and FotMob
xG are not comparable with each other.

Examples:

```bash
python -m fstats compare --team Arsenal                                   # corners + set pieces, last vs this season
python -m fstats compare --team Liverpool --situations open_play --seasons 2024 2025 current
python -m fstats change --situation corners --team Arsenal                # every team, this vs last season
python -m fstats change --league La_liga --situation set_pieces --side for
```

## 3. Run it

From the repo root (install once with `pip install -r requirements.txt`):

```bash
python -m fstats xg --league EPL --season current --situation set_pieces --side against --stat xG
```

The command prints JSON: the ranked `table`, `focus` (the named team, if any) and
`image` (the PNG path). Data is cached for 6 hours in `data/cache/`; add
`--refresh` when the user wants the very latest numbers.

Give the command a long timeout (10 minutes) the first time a league-season is
fetched from FotMob. If the JSON has `notes`, the fallback was used; tell the user
which source the numbers come from.

If it prints `{"error": ...}`:
- **Both sources unavailable**: tell the user and suggest trying later. Never make numbers up. `--sample` renders with fake data
  (stamped "SAMPLE DATA") only when the user explicitly asks for a test image.
- **No team matches**: the error lists the valid team names; pick the right one and rerun.

## 4. Answer

If the user asks for numbers only / no chart, answer from the JSON and don't send the image.

1. Show the image to the user (send the PNG file if a file-sending tool is
   available, otherwise give its path).
2. Under it, give the answer in two or three lines: the top 3 (and the named
   team's value and rank if there is one), the totals, and what the situation
   covers (e.g. "set pieces = corners, indirect set pieces and direct free kicks;
   penalties excluded").
3. Mention the data source (Understat or FotMob/Opta) and that numbers are as of today.

Only the leagues listed above are set up. For another competition, say so instead
of guessing; it can be added in `fstats/leagues.py` with its FotMob league id.
