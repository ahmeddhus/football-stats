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


def render(res: Result, out: Path, theme: str = "light") -> Path:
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
    fig.text(0.02, 1 - 0.32 / fig_h, _cap(title_for(res)),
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
        foot = "SAMPLE DATA, NOT REAL STATISTICS · " + foot
    fig.text(0.02, 0.2 / fig_h, foot, fontsize=8, color=th["muted"],
             fontweight="bold" if res.sample else "normal")

    top = 1 - (1.55 if len(parts) > 1 else 1.2) / fig_h
    fig.subplots_adjust(left=0.24, right=0.97, top=top, bottom=0.55 / fig_h)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, facecolor=th["surface"])
    plt.close(fig)
    return out
