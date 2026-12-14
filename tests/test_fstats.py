import json
from datetime import date
from pathlib import Path

import pytest

from fstats import charts, metrics
from fstats.cli import main
from fstats.sources.understat import extract_embedded

SAMPLE = json.loads((Path(__file__).parent / "fixtures" / "sample_epl.json").read_text())


def test_current_season():
    assert metrics.current_season(date(2026, 12, 14)) == 2026
    assert metrics.current_season(date(2027, 3, 1)) == 2026
    assert metrics.current_season(date(2027, 8, 1)) == 2027


def test_set_pieces_against_sums_three_situations():
    res = metrics.build(SAMPLE, league="EPL", season=2026)
    row = res.rows[0]
    src = next(t for t in SAMPLE if t["team"] == row.team)["situation"]
    expected = sum(src[k]["against"]["xG"] for k in ("FromCorner", "SetPiece", "DirectFreekick"))
    assert row.total == pytest.approx(expected)
    totals = [r.total for r in res.rows]
    assert totals == sorted(totals, reverse=True)
    assert [r.rank for r in res.rows] == list(range(1, 21))


def test_side_for_uses_team_numbers():
    res = metrics.build(SAMPLE, league="EPL", season=2026, group="penalties", side="for", stat="goals")
    for r in res.rows:
        src = next(t for t in SAMPLE if t["team"] == r.team)["situation"]
        assert r.total == src["Penalty"]["goals"]


@pytest.mark.parametrize("query,team", [
    ("arsenal", "Arsenal"), ("Spurs", "Tottenham"), ("man utd", "Manchester United"),
    ("Wolves", "Wolverhampton Wanderers"), ("Forest", "Nottingham Forest"), ("brentfrd", "Brentford"),
])
def test_team_matching(query, team):
    assert metrics.match_team(query, [t["team"] for t in SAMPLE]) == team


def test_unknown_team():
    with pytest.raises(ValueError):
        metrics.match_team("Real Madrid", [t["team"] for t in SAMPLE])


def test_extract_embedded_hex_escaped():
    html = "<script>var teamsData = JSON.parse('\\x7B\\x22a\\x22\\x3A1\\x7D');</script>"
    assert extract_embedded(html, "teamsData") == {"a": 1}


def test_render_png(tmp_path):
    res = metrics.build(SAMPLE, league="EPL", season=2026, team="Arsenal", sample=True)
    out = charts.render(res, tmp_path / "x.png", theme="dark")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_cli_sample(tmp_path, capsys):
    out = tmp_path / "c.png"
    assert main(["xg", "--sample", "--team", "Chelsea", "--per-match", "--out", str(out)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["focus"]["team"] == "Chelsea" and data["sample_data"] is True
    assert out.exists()


# ---- FotMob ----
from fstats.sources import fotmob  # noqa: E402


def _match(home, away, shots):
    return {"home": {"id": home, "name": f"T{home}"}, "away": {"id": away, "name": f"T{away}"},
            "has_shotmap": True, "shots": shots}


def test_fotmob_aggregate_for_and_against():
    matches = [
        _match(1, 2, [
            {"team": 1, "xg": 0.3, "goal": True, "situation": "FromCorner"},
            {"team": 1, "xg": 0.1, "goal": False, "situation": "ThrowInSetPiece"},
            {"team": 2, "xg": 0.76, "goal": True, "situation": "Penalty"},
            {"team": 2, "xg": 0.2, "goal": False, "situation": "FastBreak"},
        ]),
        _match(2, 3, [{"team": 3, "xg": 0.05, "goal": False, "situation": "FreeKick"}]),
        {**_match(1, 3, []), "has_shotmap": False},
    ]
    by = {t["team"]: t for t in fotmob.aggregate(matches)}
    assert by["T1"]["matches"] == 1 and by["T2"]["matches"] == 2
    s1, s2 = by["T1"]["situation"], by["T2"]["situation"]
    assert s1["FromCorner"]["xG"] == 0.3 and s1["FromCorner"]["goals"] == 1
    assert s1["SetPiece"]["xG"] == 0.1                      # throw-in set piece
    assert s2["FromCorner"]["against"]["xG"] == 0.3
    assert s2["SetPiece"]["against"]["shots"] == 1
    assert s1["Penalty"]["against"]["goals"] == 1
    assert s1["OpenPlay"]["against"]["xG"] == 0.2           # fast break counts as open play
    assert s2["DirectFreekick"]["against"]["xG"] == 0.05
    total_for = sum(s["xG"] for t in by.values() for s in t["situation"].values())
    total_against = sum(s["against"]["xG"] for t in by.values() for s in t["situation"].values())
    assert total_for == pytest.approx(total_against)


def test_fotmob_next_data():
    html = '<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"a":1}}}</script>'
    assert fotmob.next_data(html) == {"a": 1}
    with pytest.raises(Exception):
        fotmob.next_data("<html></html>")


def test_calendar_seasons():
    assert metrics.current_season(date(2026, 12, 14), calendar=True) == 2026
    assert metrics.season_label(2026, calendar=True) == "2026"
    assert fotmob.season_param(2026) == "2026/2027"
    assert fotmob.season_param(2026, calendar=True) == "2026"


def test_spurs_alias_matches_fotmob_name():
    assert metrics.match_team("Spurs", ["Tottenham Hotspur", "Arsenal"]) == "Tottenham Hotspur"
    assert metrics.match_team("brighton", ["Brighton & Hove Albion", "Arsenal"]) == "Brighton & Hove Albion"
