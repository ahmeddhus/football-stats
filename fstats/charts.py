"""Render a Result as a blog-ready PNG (ranked, stacked horizontal bars)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from .metrics import GROUP_LABELS, SITUATIONS, STATS, Result, season_label  # noqa: E402
from .leagues import LEAGUES, SOURCE_NAMES  # noqa: E402

# Fixed colour per situation (colour follows the situation, whatever the question).
# Checked for colour-blind separation in the stacking order used by GROUPS.
THEMES = {
    "light": {
        "surface": "#ffffff", "text": "#191919", "muted": "#666666", "grid": "#e6e6e6",
        "band": "#f1f1f1",
        "series": {"OpenPlay": "#ee7fac", "FromCorner": "#257de0", "SetPiece": "#f47230",
                   "DirectFreekick": "#00b894", "Penalty": "#f2a600"},
    },
    "dark": {
        "surface": "#191919", "text": "#efefef", "muted": "#9c9c9c", "grid": "#303030",
        "band": "#2a2a2a",
        "series": {"OpenPlay": "#e24d8b", "FromCorner": "#338ced", "SetPiece": "#e76624",
                   "DirectFreekick": "#00a888", "Penalty": "#d28e05"},
    },
}


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def _cap(text: str) -> str:
    return text if text.startswith("xG") else text[0].upper() + text[1:]


def rank_phrase(rank: int, n: int) -> str:
    if rank == 1:
        return f"the most of {n} teams"
    if rank == n:
        return f"the fewest of {n} teams"
    return f"{ordinal(rank)} most of {n} teams"


def title_for(res: Result) -> str:
    verb = "conceded" if res.side == "against" else "created"
    what = res.stat if res.stat == "xG" else STATS[res.stat].lower()
    per = " per match" if res.per_match else ""
    return f"{what} {verb} from {GROUP_LABELS[res.group]}{per}"


def render(res: Result, out: Path, theme: str = "light", title: str | None = None) -> Path:
    th = THEMES[theme]
    rows = res.rows
    n = len(rows)
    parts = res.parts

    fig_h = 2.2 + 0.36 * n
    fig, ax = plt.subplots(figsize=(10, fig_h), dpi=200)
    fig.patch.set_facecolor(th["surface"])
    ax.set_facecolor(th["surface"])

    ys = list(range(n))[::-1]  # rank 1 at the top
    scale = (lambda r: 1 / r.matches) if res.per_match else (lambda r: 1)
    max_val = max((r.value(res.per_match) for r in rows), default=1) or 1

    for y, r in zip(ys, rows):
        if r.team == res.focus:
            ax.axhspan(y - 0.5, y + 0.5, color=th["band"], zorder=0, lw=0)
        left = 0.0
        for key in parts:
            v = r.parts[key] * (scale(r) if r.matches else 0)
            ax.barh(y, v, left=left, height=0.62, color=th["series"][key],
                    edgecolor=th["surface"], linewidth=1.2, zorder=2)
            left += v
        fmt = f"{left:.2f}" if res.per_match or res.stat == "xG" else f"{left:.0f}"
        ax.text(left + max_val * 0.012, y, fmt, va="center", ha="left", fontsize=9,
                color=th["text"], fontweight="bold" if r.team == res.focus else "normal", zorder=3)

    ax.set_yticks(ys)
    ax.set_yticklabels([f"{r.rank}. {r.team}" for r in rows], fontsize=9.5, color=th["text"])
    for lbl, r in zip(ax.get_yticklabels(), rows):
        if r.team == res.focus:
            lbl.set_fontweight("bold")
    ax.set_xlim(0, max_val * 1.12)
    ax.set_ylim(-0.6, n - 0.4)
    ax.tick_params(axis="x", colors=th["muted"], labelsize=8.5, length=0)
    ax.tick_params(axis="y", length=0, pad=6)
    ax.grid(axis="x", color=th["grid"], linewidth=0.8, zorder=1)
    for s in ax.spines.values():
        s.set_visible(False)

    # Header
    league = LEAGUES.get(res.league, {}).get("name", res.league)
    fig.text(0.02, 1 - 0.32 / fig_h, title or _cap(title_for(res)),
             fontsize=16, fontweight="bold", color=th["text"], va="top")
    sub = f"{league} {season_label(res.season, res.calendar)} · ranked, most at the top"
    if res.focus:
        f = next(r for r in rows if r.team == res.focus)
        val = f.value(res.per_match)
        unit = res.stat if res.stat != "goals" else "goals"
        sub = (f"{league} {season_label(res.season, res.calendar)} · {res.focus}: {val:.2f} {unit}, "
               f"{rank_phrase(f.rank, n)} ({f.matches} matches)")
    fig.text(0.02, 1 - 0.78 / fig_h, sub, fontsize=10.5, color=th["muted"], va="top")

    if len(parts) > 1:
        handles = [plt.Rectangle((0, 0), 1, 1, color=th["series"][k]) for k in parts]
        fig.legend(handles, [SITUATIONS[k] for k in parts], loc="upper left",
                   bbox_to_anchor=(0.02, 1 - 1.05 / fig_h), ncol=len(parts), frameon=False,
                   fontsize=9, labelcolor=th["text"], handlelength=1.1, handleheight=0.9,
                   columnspacing=1.4)

    foot = f"Data: {SOURCE_NAMES.get(res.source, res.source)} · generated {date.today():%d %b %Y}"
    if res.sample:
        foot = f"SAMPLE DATA, NOT REAL STATISTICS · generated {date.today():%d %b %Y}"
    fig.text(0.02, 0.2 / fig_h, foot, fontsize=8, color=th["muted"],
             fontweight="bold" if res.sample else "normal")

    top = 1 - (1.55 if len(parts) > 1 else 1.2) / fig_h
    fig.subplots_adjust(left=0.24, right=0.97, top=top, bottom=0.55 / fig_h)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=th["surface"])
    plt.close(fig)
    return out


# ---- Season comparison and change charts --------------------------------------

SEASON_COLOURS = {"light": ["#257de0", "#f47230"], "dark": ["#338ced", "#e76624"]}
CHANGE_COLOURS = {"light": {"worse": "#ec4647", "better": "#257de0"},
                  "dark": {"worse": "#eb6263", "better": "#338ced"}}


def _setup(figsize, th):
    fig, ax = plt.subplots(figsize=figsize, dpi=200)
    fig.patch.set_facecolor(th["surface"])
    ax.set_facecolor(th["surface"])
    for s in ax.spines.values():
        s.set_visible(False)
    return fig, ax


def _what(side: str, stat: str) -> str:
    what = stat if stat == "xG" else STATS[stat].lower()
    return f"{what} {'conceded' if side == 'against' else 'created'}"


def _group_name(g: str) -> str:
    name = GROUP_LABELS[g]
    return name[0].upper() + name[1:]


def render_compare(comp, out: Path, theme: str = "light", title: str | None = None) -> Path:
    """Grouped bars: one team's per-match value per situation, per season, with league averages."""
    th = THEMES[theme]
    seasons = comp.seasons[-2:] if len(comp.seasons) > 2 else comp.seasons
    colours = SEASON_COLOURS[theme]
    groups = comp.groups
    fig, ax = _setup((max(7.5, 3 + 2.4 * len(groups)), 5.6), th)
    n = len(seasons)
    w = 0.7 / n
    top = 0.0
    for i, s in enumerate(seasons):
        xs = [x + (i - (n - 1) / 2) * (w + 0.02) for x in range(len(groups))]
        vals = [s.values[g] for g in groups]
        label = f"{season_label(s.season, comp.calendar)} ({s.matches} matches)"
        ax.bar(xs, vals, w, color=colours[i % len(colours)], label=label, zorder=2)
        for x, g, v in zip(xs, groups, vals):
            avg = s.averages[g]
            top = max(top, v, avg)
            ax.text(x, v, f"{v:.2f}\n", ha="center", va="bottom", fontsize=11,
                    fontweight="bold", color=th["text"], linespacing=0.9)
            r = s.ranks[g]
            rank_txt = "the most" if r == 1 else "the fewest" if r == s.teams else f"{ordinal(r)} most"
            ax.text(x, 0, f"\n{rank_txt}", ha="center", va="top", fontsize=8.5,
                    color=th["muted"])
            ax.plot([x - w / 2, x + w / 2], [avg, avg], color=th["text"], lw=1.6,
                    ls=(0, (3, 2)), zorder=3)
    ax.plot([], [], color=th["text"], lw=1.6, ls=(0, (3, 2)), label="League average that season")
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(["\n\n" + _group_name(g) for g in groups], fontsize=11.5, color=th["text"])
    ax.tick_params(axis="y", colors=th["muted"], labelsize=9, length=0)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=th["grid"], lw=0.8, zorder=1)
    ax.set_ylim(0, top * 1.12 or 1)

    league = LEAGUES.get(comp.league, {}).get("name", comp.league)
    default = f"{comp.team}: {_what(comp.side, comp.stat)} per match"
    if len(groups) == 1:
        default = f"{comp.team}: {_what(comp.side, comp.stat)} from {GROUP_LABELS[groups[0]]} per match"
    fig.text(0.03, 0.955, title or default, fontsize=15, fontweight="bold", color=th["text"], va="top")
    better = "fewer is better" if comp.side == "against" else "more is better"
    fig.text(0.03, 0.895, f"{league} · {' vs '.join(season_label(s.season, comp.calendar) for s in seasons)}"
             f" · {better} · rank among {seasons[-1].teams} teams under each bar",
             fontsize=10, color=th["muted"], va="top")
    fig.legend(loc="upper left", bbox_to_anchor=(0.03, 0.85), ncol=n + 1, frameon=False,
               fontsize=9, labelcolor=th["text"])
    notes = []
    if any(g.startswith("set_pieces") for g in groups):
        notes.append("Set pieces = corners + indirect set pieces + direct free kicks"
                     + ("" if "set_pieces_incl_pens" in groups else "; penalties excluded"))
    notes.append(f"Data: {SOURCE_NAMES.get(comp.source, comp.source)} · generated {date.today():%d %b %Y}")
    fig.text(0.03, 0.02, " · ".join(notes), fontsize=7.5, color=th["muted"])
    fig.subplots_adjust(left=0.08, right=0.97, top=0.75, bottom=0.17)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=th["surface"])
    plt.close(fig)
    return out


def render_change(ch, out: Path, theme: str = "light", title: str | None = None) -> Path:
    """Diverging bars: each team's change in a per-match value between two seasons."""
    th = THEMES[theme]
    cols = CHANGE_COLOURS[theme]
    rows = ch.rows
    n = len(rows)
    fig_h = 2.4 + 0.36 * n
    fig, ax = _setup((9.5, fig_h), th)
    ys = list(range(n))[::-1]
    worse_if_up = ch.side == "against"
    for y, (team, _b, _a, c) in zip(ys, rows):
        if team == ch.focus:
            ax.axhspan(y - 0.5, y + 0.5, color=th["band"], lw=0, zorder=0)
        worse = (c > 0) == worse_if_up and c != 0
        ax.barh(y, c, 0.62, color=cols["worse"] if worse else cols["better"], zorder=2)
        pad = max(abs(r[3]) for r in rows) * 0.02
        ax.text(c + (pad if c >= 0 else -pad), y, f"{c:+.2f}", va="center",
                ha="left" if c >= 0 else "right", fontsize=9, color=th["text"],
                fontweight="bold" if team == ch.focus else "normal")
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=9.5, color=th["text"])
    for lbl in ax.get_yticklabels():
        if lbl.get_text() == ch.focus:
            lbl.set_fontweight("bold")
    ax.axvline(0, color=th["muted"], lw=1, zorder=3)
    lim = max(abs(r[3]) for r in rows) * 1.25 or 1
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-0.6, n - 0.4)
    ax.tick_params(axis="x", colors=th["muted"], labelsize=8.5, length=0)
    ax.tick_params(axis="y", length=0, pad=6)
    ax.grid(axis="x", color=th["grid"], lw=0.8, zorder=1)

    league = LEAGUES.get(ch.league, {}).get("name", ch.league)
    s_from, s_to = season_label(ch.before, ch.calendar), season_label(ch.after, ch.calendar)
    default = f"Change in {_what(ch.side, ch.stat)} from {GROUP_LABELS[ch.group]} per match"
    fig.text(0.02, 1 - 0.3 / fig_h, title or _cap(default), fontsize=15, fontweight="bold",
             color=th["text"], va="top")
    sub = f"{league} · {s_to} vs {s_from}"
    if ch.focus:
        i = [r[0] for r in rows].index(ch.focus)
        c = rows[i][3]
        word = "rise" if c > 0 else "fall"
        pos = (i + 1) if c > 0 else (n - i)
        sub += f" · {ch.focus}: {c:+.2f}, the {'biggest' if pos == 1 else ordinal(pos) + ' biggest'} {word} of {n} teams"
    fig.text(0.02, 1 - 0.75 / fig_h, sub, fontsize=10.5, color=th["muted"], va="top")
    worse_word = "more" if worse_if_up else "less"
    fig.text(0.02, 1 - 1.12 / fig_h,
             f"Red = {_what(ch.side, ch.stat).split(' ')[1]} {worse_word} than {s_from} (worse), blue = better",
             fontsize=9, color=th["muted"], va="top")
    foot = f"Data: {SOURCE_NAMES.get(ch.source, ch.source)} · generated {date.today():%d %b %Y}"
    if ch.left_out:
        foot = f"Not in both seasons, left out: {', '.join(ch.left_out)} · " + foot
    fig.text(0.02, 0.22 / fig_h, foot, fontsize=7.5, color=th["muted"])
    fig.subplots_adjust(left=0.24, right=0.96, top=1 - 1.55 / fig_h, bottom=0.6 / fig_h)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=th["surface"])
    plt.close(fig)
    return out
