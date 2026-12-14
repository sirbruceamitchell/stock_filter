"""Paths and declared settings.

Everything that both the offline pipeline and the app need to agree on lives
here, so there is exactly one source of truth for defaults (CLAUDE.md §8).
"""

from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
CONFIG_DIR = ROOT / "config"
SETTINGS_PATH = CONFIG_DIR / "settings.yaml"

# Files written by the offline pipeline and read by the app.
DAILY_PARQUET = DATA_PROCESSED / "daily.parquet"
GARCH_PARAMS_PARQUET = DATA_PROCESSED / "garch_params.parquet"
MARKOV_PARQUET = DATA_PROCESSED / "markov.parquet"
EPISODES_PARQUET = DATA_PROCESSED / "episodes.parquet"
SP500TR_PARQUET = DATA_PROCESSED / "sp500tr.parquet"
SHILLER_PARQUET = DATA_PROCESSED / "shiller.parquet"
STOCKS_PARQUET = DATA_PROCESSED / "stocks.parquet"
REFERENCE_PARQUET = DATA_PROCESSED / "reference_default.parquet"
REFERENCE_TABLE_PARQUET = DATA_PROCESSED / "reference_outcome_table.parquet"
REFERENCE_TABLE8_PARQUET = DATA_PROCESSED / "reference_outcome_table8.parquet"
MANIFEST_PATH = DATA_PROCESSED / "manifest.json"

TRADING_DAYS_PER_YEAR = 252


@functools.lru_cache(maxsize=1)
def settings() -> dict[str, Any]:
    """The declared settings from config/settings.yaml."""
    with open(SETTINGS_PATH) as fh:
        return yaml.safe_load(fh)


def control(name: str) -> dict[str, Any]:
    return settings()["controls"][name]


def default_controls() -> dict[str, Any]:
    """The §2 defaults, resolved to the values the computation functions take.

    Returned as the exact kwargs accepted by :func:`src.states.classify`,
    :func:`src.outcomes.outcome_table` and :func:`src.backtest.run_rule`, so
    "the default settings" means one thing everywhere (pipeline reference
    outputs, tests, and the app's initial render).
    """
    c = settings()["controls"]
    return {
        "trend_memory_label": c["trend_memory"]["default"],
        "trend_memory_days": c["trend_memory"]["options"][c["trend_memory"]["default"]],
        "vol_threshold_pct": c["vol_threshold_pct"]["default"],
        "horizon_label": c["horizon"]["default"],
        "horizon_days": c["horizon"]["options"][c["horizon"]["default"]],
        "crash_threshold_pct": c["crash_threshold_pct"]["default"],
        "vol_source": c["vol_source"]["options"][c["vol_source"]["default"]],
        "cost_bps": c["cost_bps"]["default"],
        "credit_threshold_pct": c["credit_threshold_pct"]["default"],
        "credit_source": c["credit_source"]["options"][c["credit_source"]["default"]],
        "credit_axis": bool(c["credit_axis"]["default"]),
        "credit_percentile_window": c["credit_percentile_window"]["options"][
            c["credit_percentile_window"]["default"]
        ],
    }


def show_decisions_page() -> bool:
    """Panel 8 visibility.

    Precedence: environment variable (so a deployment can override without a
    code change) > config/settings.yaml. Streamlit secrets are consulted by the
    page itself, which is the only place `st` is importable.
    """
    env = os.environ.get("SHOW_DECISIONS_PAGE")
    if env is not None:
        return env.strip().lower() in {"1", "true", "yes", "on"}
    return bool(settings()["report"]["show_decisions_page"])


# Display names and colors for the four states. Fixed here so every chart and
# table in the app agrees.
STATE_ORDER = ["calm-up", "turbulent-up", "calm-down", "turbulent-down"]
# Validated as a categorical palette against the light chart surface:
# lightness band, chroma floor, adjacent-pair CVD separation (worst pair
# amber/green, protan dE 9.6), normal-vision floor (19.2) and >= 3:1 contrast
# all pass. State identity is additionally carried by text in every legend,
# table and hover label, so it is never colour alone.
STATE_COLORS = {
    "calm-up": "#1b7f4b",         # green: benign
    "turbulent-up": "#b58900",    # amber: rising but rough
    "calm-down": "#2d6ebd",       # blue: drifting down quietly
    "turbulent-down": "#a5342a",  # red: both signals adverse
}
STATE_LABELS = {
    "calm-up": "Calm · trend up",
    "turbulent-up": "Turbulent · trend up",
    "calm-down": "Calm · trend down",
    "turbulent-down": "Turbulent · trend down",
}

# The credit axis (phase 2, DECISIONS.md C5-C6). "Tight" and "wide" are the
# credit analyst's words and cannot be confused with calm/turbulent.
CREDIT_LEGS = ["tight", "wide"]
CREDIT_LEG_LABELS = {"tight": "credit tight", "wide": "credit wide"}

# Eight states: each trend x volatility state split by credit, so the credit
# contrast sits adjacent in every table and the four-state reading survives.
STATE8_ORDER = [
    f"{state}-{leg}" for state in STATE_ORDER for leg in CREDIT_LEGS
]
STATE8_LABELS = {
    f"{state}-{leg}": f"{STATE_LABELS[state]} · {CREDIT_LEG_LABELS[leg]}"
    for state in STATE_ORDER
    for leg in CREDIT_LEGS
}


def split_state8(name: str) -> tuple[str, str]:
    """``"calm-up-wide"`` -> ``("calm-up", "wide")``."""
    base, _, leg = name.rpartition("-")
    if leg not in CREDIT_LEGS or base not in STATE_ORDER:
        raise ValueError(f"not an eight-state name: {name!r}")
    return base, leg


def state_order(credit_axis: bool) -> list[str]:
    """The canonical state order for the active axis count."""
    return list(STATE8_ORDER if credit_axis else STATE_ORDER)


def state_color(name: str) -> str:
    """Hue for a four- or eight-state name.

    An eight-state cell keeps the hue of its trend x volatility parent: credit
    is carried by texture and by text, never by four additional hues, because
    eight categorical hues cannot be told apart reliably.
    """
    if name in STATE_COLORS:
        return STATE_COLORS[name]
    base, _ = split_state8(name)
    return STATE_COLORS[base]


def state_label(name: str) -> str:
    """Display label for a four- or eight-state name.

    Falls back to the name itself rather than raising: callers also pass the
    outcome tables' ``"all days"`` base row through here, and a label helper
    must never be the thing that takes a page down.
    """
    if name in STATE_LABELS:
        return STATE_LABELS[name]
    return STATE8_LABELS.get(name, name)


def is_credit_wide(name: str) -> bool:
    """True for an eight-state name on the wide leg; False for anything else."""
    try:
        return split_state8(name)[1] == "wide"
    except ValueError:
        return False

# Chart surface and ink. The app pins Streamlit's light theme, so the charts
# commit to a single light look rather than carrying two half-tuned ones.
SURFACE = "#ffffff"
SURFACE_ALT = "#f3f4f6"
INK = "#111827"
INK_MUTED = "#6b7280"
GRID = "#e5e7eb"

# Neutral series ink, for traces that carry no categorical identity.
SERIES_PRIMARY = "#111827"
SERIES_SECONDARY = "#6b7280"
RECESSION_FILL = "#d8d5d0"

# Credit-wide spans render as a band, the way recession bars already do, so the
# credit axis costs exactly one hue instead of doubling the state palette to
# eight: "tight" is the absence of the band. Validated pairwise against all four
# state hues and the recession fill — worst CVD separation ΔE 9.3 (deutan, vs
# the blue), normal-vision floor 18.4, chroma and 3:1 contrast pass. Credit also
# travels as text in every legend, table row and hover label.
CREDIT_WIDE_FILL = "#7a2e8a"

# Sequential ramp (magnitude), single hue, lightness monotone.
SEQ_RED = ["#fbf0ee", "#f3d7d1", "#e7b3a9", "#d78b7e", "#c2604f", "#a5342a"]
SEQ_BLUE = ["#eef3fa", "#d2e0f2", "#a9c4e6", "#7aa3d6", "#4c81c6", "#2d6ebd"]
# Diverging ramp (polarity), two hues with a neutral grey midpoint.
DIVERGING = ["#a5342a", "#c2604f", "#d78b7e", "#e8e6e3", "#7aa3d6", "#4c81c6", "#2d6ebd"]

VOL_SOURCE_COLUMNS = {
    "garch_wf": ("sigma_garch_wf", "volpct_garch_wf", "sbar_garch_wf"),
    "garch_fs": ("sigma_garch_fs", "volpct_garch_fs", "sbar_garch_fs"),
    "ewma": ("sigma_ewma", "volpct_ewma", "sbar_ewma"),
}

VOL_SOURCE_CAVEAT = {
    "garch_wf": "Causal: parameters refit each year-end on data available then.",
    "garch_fs": "Mild look-ahead: one parameter set fitted on the whole history.",
    "ewma": "Causal: fixed decay, no fitted parameters.",
}

DISCLAIMER = (
    "Educational analysis of historical data, not investment advice. "
    "Nothing here forecasts the timing, size, or likelihood of any future "
    "market move."
)
