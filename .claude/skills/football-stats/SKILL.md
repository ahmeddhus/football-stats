---
name: football-stats
description: Answer football (soccer) statistics questions with a blog-ready image. Use whenever the user asks for xG, goals or shots for or against teams, broken down by situation (set pieces, corners, free kicks, penalties, open play), in the Premier League, La Liga, Bundesliga, Serie A, Ligue 1 or Russian Premier League, e.g. "find the xG each team conceded from set pieces in the Premier League this season".
---

# Football stats -> image

This repo answers a stats question by running one command that fetches free data
from Understat, ranks every team in the league, and saves a PNG chart.

## 1. Translate the question into options

| Question says | Option |
|---|---|
| Premier League / PL / EPL | `--league EPL` |
| La Liga | `--league La_liga` |
| Bundesliga | `--league Bundesliga` |
| Serie A | `--league Serie_A` |
| Ligue 1 | `--league Ligue_1` |
| Russian league | `--league RFPL` |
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
| indirect free kicks / other set pieces | `--situation indirect_set_pieces` |
| penalties | `--situation penalties` |
| open play | `--situation open_play` |
| non-penalty xG | `--situation non_penalty` |
| everything / total | `--situation all` |
| per game / per 90 / per match | `--per-match` |
| one team is named ("how did Arsenal...") | `--team "<name>"` (nicknames like Spurs, Man Utd, Wolves work); it is highlighted |
| dark image / dark mode | `--theme dark` |

If the question is ambiguous (e.g. "free kicks" could mean direct or all set
pieces), pick the most likely option and say which one you used.

## 2. Run it

From the repo root (install once with `pip install -r requirements.txt`):

```bash
python -m fstats xg --league EPL --season current --situation set_pieces --side against --stat xG
```

The command prints JSON: the ranked `table`, `focus` (the named team, if any) and
`image` (the PNG path). Data is cached for 6 hours in `data/cache/`; add
`--refresh` when the user wants the very latest numbers.

If it prints `{"error": ...}`:
- **Understat unavailable / maintenance page**: tell the user Understat is down
  and to try later. Never make numbers up. `--sample` renders with fake data
  (stamped "SAMPLE DATA") only when the user explicitly asks for a test image.
- **No team matches**: the error lists the valid team names; pick the right one and rerun.

## 3. Answer

1. Show the image to the user (send the PNG file if a file-sending tool is
   available, otherwise give its path).
2. Under it, give the answer in two or three lines: the top 3 (and the named
   team's value and rank if there is one), the totals, and what the situation
   covers (e.g. "set pieces = corners, indirect set pieces and direct free kicks;
   penalties excluded").
3. Mention the data source (Understat) and that numbers are as of today.

Understat only has these six leagues. For other competitions, say so instead of guessing.
