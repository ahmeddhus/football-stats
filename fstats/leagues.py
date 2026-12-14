"""Leagues the tool knows, and which source covers each.

`understat` is the Understat league code (None = not on Understat).
`fotmob` is the FotMob league id.
`calendar` = season runs Jan-Dec (e.g. MLS), so the season is a single year.
"""

LEAGUES = {
    "EPL": {"name": "Premier League", "understat": "EPL", "fotmob": 47},
    "La_liga": {"name": "La Liga", "understat": "La_liga", "fotmob": 87},
    "Bundesliga": {"name": "Bundesliga", "understat": "Bundesliga", "fotmob": 54},
    "Serie_A": {"name": "Serie A", "understat": "Serie_A", "fotmob": 55},
    "Ligue_1": {"name": "Ligue 1", "understat": "Ligue_1", "fotmob": 53},
    "RFPL": {"name": "Russian Premier League", "understat": "RFPL", "fotmob": 63},
    "Championship": {"name": "Championship", "understat": None, "fotmob": 48},
    "Champions_League": {"name": "Champions League", "understat": None, "fotmob": 42},
    "Europa_League": {"name": "Europa League", "understat": None, "fotmob": 73},
    "Eredivisie": {"name": "Eredivisie", "understat": None, "fotmob": 57},
    "Primeira_Liga": {"name": "Liga Portugal", "understat": None, "fotmob": 61},
    "Saudi_Pro_League": {"name": "Saudi Pro League", "understat": None, "fotmob": 536},
    "Egyptian_Premier_League": {"name": "Egyptian Premier League", "understat": None, "fotmob": 519},
    "MLS": {"name": "MLS", "understat": None, "fotmob": 130, "calendar": True},
}

SOURCE_NAMES = {"understat": "Understat", "fotmob": "FotMob (Opta xG)", "sample": "SAMPLE DATA, NOT REAL STATISTICS"}
