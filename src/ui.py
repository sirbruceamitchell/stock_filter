"""Shared Streamlit furniture: the sidebar controls, callouts, and the footer.

The sidebar is rebuilt on every page (Streamlit's multipage layout gives each
page its own sidebar), but the widget keys are shared, so a control set on the
Explorer page is still set when the reader moves to What followed.
"""

from __future__ import annotations

import html
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from . import config as C
from .appdata import load_manifest


@dataclass
class Controls:
    trend_memory_label: str
    trend_memory_days: int
    vol_threshold_pct: int
    horizon_label: str
    horizon_days: int
    crash_threshold_pct: int
    vol_source: str
    vol_source_label: str
    cost_bps: int
    credit_axis: bool
    credit_threshold_pct: int
    credit_source: str
    credit_source_label: str
    credit_percentile_window: int
    credit_window_label: str

    @property
    def key(self) -> tuple:
        return (
            self.vol_source, self.trend_memory_days, self.vol_threshold_pct,
            self.horizon_days, self.crash_threshold_pct, self.cost_bps,
            self.credit_axis, self.credit_threshold_pct, self.credit_source,
            self.credit_percentile_window,
        )

    @property
    def credit_args(self) -> tuple:
        """The three arguments every credit computation takes, in order."""
        return (
            self.credit_source, self.credit_percentile_window,
            self.credit_threshold_pct,
        )


def _index_of(options: list, default) -> int:
    return options.index(default) if default in options else 0


def sidebar_controls(
    show: tuple[str, ...] = (
        "trend", "vol", "horizon", "crash", "source", "cost", "credit",
    ),
) -> Controls:
    """Render the sidebar and return the current control values.

    ``show`` lists which controls are relevant to the current page; the others
    keep their stored values but are not drawn, so a page never offers a knob
    that changes nothing on it.
    """
    mem = C.control("trend_memory")
    mem_labels = list(mem["options"].keys())
    vol_opts = list(C.control("vol_threshold_pct")["options"])
    hor = C.control("horizon")
    hor_labels = list(hor["options"].keys())
    crash_opts = list(C.control("crash_threshold_pct")["options"])
    src = C.control("vol_source")
    src_labels = list(src["options"].keys())
    cost_opts = list(C.control("cost_bps")["options"])
    cred_thr_opts = list(C.control("credit_threshold_pct")["options"])
    cred_src = C.control("credit_source")
    cred_src_labels = list(cred_src["options"].keys())
    cred_win = C.control("credit_percentile_window")
    cred_win_labels = list(cred_win["options"].keys())

    with st.sidebar:
        st.markdown("### Controls")

        if "trend" in show:
            trend_label = st.select_slider(
                "Trend memory N",
                options=mem_labels,
                value=st.session_state.get("trend_memory_label", mem["default"]),
                key="trend_memory_label",
                help="How much past return history the drift filter remembers. "
                     "Shorter reacts faster and is noisier; longer is steadier and lags more.",
            )
        else:
            trend_label = st.session_state.get("trend_memory_label", mem["default"])

        if "vol" in show:
            vol_threshold = st.select_slider(
                "Call it turbulent above this percentile",
                options=vol_opts,
                value=st.session_state.get("vol_threshold_pct", C.control("vol_threshold_pct")["default"]),
                key="vol_threshold_pct",
                help="Volatility is compared with its own history up to that day. "
                     "The 80th percentile means 'more turbulent than four days in five so far'.",
            )
        else:
            vol_threshold = st.session_state.get(
                "vol_threshold_pct", C.control("vol_threshold_pct")["default"]
            )

        if "horizon" in show:
            horizon_label = st.select_slider(
                "Forward horizon h",
                options=hor_labels,
                value=st.session_state.get("horizon_label", hor["default"]),
                key="horizon_label",
                help="How far ahead the 'what followed' tables look.",
            )
        else:
            horizon_label = st.session_state.get("horizon_label", hor["default"])

        if "crash" in show:
            crash_threshold = st.select_slider(
                "Call it a crash at a fall of",
                options=crash_opts,
                value=st.session_state.get("crash_threshold_pct", C.control("crash_threshold_pct")["default"]),
                format_func=lambda v: f"{v}%",
                key="crash_threshold_pct",
                help="Measured as the deepest fall from the starting day's close, "
                     "at any point inside the horizon.",
            )
        else:
            crash_threshold = st.session_state.get(
                "crash_threshold_pct", C.control("crash_threshold_pct")["default"]
            )

        if "source" in show:
            source_label = st.radio(
                "Volatility source",
                options=src_labels,
                index=_index_of(src_labels, st.session_state.get("vol_source_label", src["default"])),
                key="vol_source_label",
                help="Walk-forward refits each year on data available then. "
                     "Full-sample uses one fit on all history — a mild look-ahead.",
            )
        else:
            source_label = st.session_state.get("vol_source_label", src["default"])

        if "cost" in show:
            cost = st.select_slider(
                "Cost per switch",
                options=cost_opts,
                value=st.session_state.get("cost_bps", C.control("cost_bps")["default"]),
                format_func=lambda v: f"{v} bps",
                key="cost_bps",
                help="Charged on the whole position each time the rule moves in or out.",
            )
        else:
            cost = st.session_state.get("cost_bps", C.control("cost_bps")["default"])

        st.caption(
            f"Volatility source: {C.VOL_SOURCE_CAVEAT[src['options'][source_label]]}"
        )

        # Credit axis (phase 2). Grouped in an expander because it adds four
        # knobs to a sidebar that already had six, and the default answer to all
        # four is "leave them alone".
        cred_default_axis = bool(C.control("credit_axis")["default"])
        if "credit" in show:
            with st.expander("Credit axis", expanded=False):
                credit_axis = st.checkbox(
                    "Use credit as a third axis (8 states)",
                    value=st.session_state.get("credit_axis", cred_default_axis),
                    key="credit_axis",
                    help="Off gives the four trend x volatility states. On splits "
                         "each of them by credit, which answers more but spreads "
                         "12 crash episodes across 8 cells.",
                )
                credit_threshold = st.select_slider(
                    "Call credit wide above this percentile",
                    options=cred_thr_opts,
                    value=st.session_state.get(
                        "credit_threshold_pct",
                        C.control("credit_threshold_pct")["default"],
                    ),
                    key="credit_threshold_pct",
                    help="The spread compared with its own history, the same way "
                         "volatility is.",
                )
                credit_source_label = st.radio(
                    "Spread",
                    options=cred_src_labels,
                    index=_index_of(
                        cred_src_labels,
                        st.session_state.get("credit_source_label", cred_src["default"]),
                    ),
                    key="credit_source_label",
                    help="Baa-Aaa is a pure credit-quality spread and the only one "
                         "reaching 1929-32. The daily pair starts in 1986.",
                )
                credit_window_label = st.radio(
                    "Percentile reference window",
                    options=cred_win_labels,
                    index=_index_of(
                        cred_win_labels,
                        st.session_state.get("credit_window_label", cred_win["default"]),
                    ),
                    key="credit_window_label",
                    help="Expanding ranks today against all history since 1928, "
                         "which is anchored by the 1931-33 peak. 10 years ranks it "
                         "against the recent credit cycle. Both are causal.",
                )
        else:
            credit_axis = st.session_state.get("credit_axis", cred_default_axis)
            credit_threshold = st.session_state.get(
                "credit_threshold_pct", C.control("credit_threshold_pct")["default"]
            )
            credit_source_label = st.session_state.get(
                "credit_source_label", cred_src["default"]
            )
            credit_window_label = st.session_state.get(
                "credit_window_label", cred_win["default"]
            )

        if st.button("Reset to the declared defaults", width="stretch"):
            for k in ("trend_memory_label", "vol_threshold_pct", "horizon_label",
                      "crash_threshold_pct", "vol_source_label", "cost_bps",
                      "credit_axis", "credit_threshold_pct", "credit_source_label",
                      "credit_window_label"):
                st.session_state.pop(k, None)
            st.rerun()

    return Controls(
        trend_memory_label=trend_label,
        trend_memory_days=int(mem["options"][trend_label]),
        vol_threshold_pct=int(vol_threshold),
        horizon_label=horizon_label,
        horizon_days=int(hor["options"][horizon_label]),
        crash_threshold_pct=int(crash_threshold),
        vol_source=src["options"][source_label],
        vol_source_label=source_label,
        cost_bps=int(cost),
        credit_axis=bool(credit_axis),
        credit_threshold_pct=int(credit_threshold),
        credit_source=cred_src["options"][credit_source_label],
        credit_source_label=credit_source_label,
        credit_percentile_window=int(cred_win["options"][credit_window_label]),
        credit_window_label=credit_window_label,
    )


# --------------------------------------------------------------------------
# stat strip
# --------------------------------------------------------------------------

@dataclass
class Stat:
    """One headline number for :func:`stat_strip`."""
    label: str
    value: str
    sub: str = ""
    help: str = ""
    accent: bool = False


def stat_strip(stats: list[Stat], min_width: str = "14rem") -> None:
    """Render headline numbers in a grid that reflows as the window narrows.

    ``st.columns`` keeps its column count until Streamlit's mobile breakpoint,
    so five metrics on a laptop screen end up ~130px wide and their labels get
    chopped. A CSS grid with ``auto-fit`` wraps instead: 5 across on a wide
    screen, 3, then 2, then 1, with nothing clipped at any width.
    """
    cells = []
    for s in stats:
        label = html.escape(s.label)
        if s.help:
            label = (f"<span class='stat-help' title='{html.escape(s.help)}'>"
                     f"{label}</span>")
        sub = f"<div class='stat-sub'>{html.escape(s.sub)}</div>" if s.sub else ""
        klass = "stat accent" if s.accent else "stat"
        cells.append(
            f"<div class='{klass}'>"
            f"<div class='stat-label'>{label}</div>"
            f"<div class='stat-value'>{html.escape(s.value)}</div>"
            f"{sub}</div>"
        )
    st.markdown(
        f"<div class='statstrip' style='--stat-min:{min_width}'>"
        + "".join(cells) + "</div>",
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------
# callouts
# --------------------------------------------------------------------------

def how_to_read(text: str, not_shown: str) -> None:
    """The two notes every chart carries (CLAUDE.md §2)."""
    left, right = st.columns(2)
    with left:
        st.markdown(
            f"<div class='note note-read'><b>How to read this.</b> {text}</div>",
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            f"<div class='note note-caveat'><b>What this does not show.</b> {not_shown}</div>",
            unsafe_allow_html=True,
        )


NOTE_CSS = """
<style>
  div.note {
      font-size: 0.86rem; line-height: 1.45; padding: 0.7rem 0.85rem;
      border-radius: 6px; margin: 0.1rem 0 1.1rem 0;
  }
  div.note-read   { background: #eef3fa; border-left: 3px solid #2d6ebd; }
  div.note-caveat { background: #f5f5f4; border-left: 3px solid #9ca3af; }
  div.disclaimer  {
      font-size: 0.82rem; color: #6b7280; border-top: 1px solid #e5e7eb;
      padding-top: 0.7rem; margin-top: 1.6rem;
  }

  /* Headline numbers: reflow 5 -> 3 -> 2 -> 1 across as the window narrows. */
  div.statstrip {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(var(--stat-min, 14rem), 1fr));
      gap: 0.6rem;
      margin: 0.3rem 0 1.1rem 0;
  }
  div.stat {
      background: #f3f4f6; border-left: 3px solid #cbd5e1;
      border-radius: 6px; padding: 0.6rem 0.8rem; min-width: 0;
  }
  div.stat.accent { background: #eef3fa; border-left-color: #2d6ebd; }
  div.stat .stat-label {
      font-size: 0.8rem; line-height: 1.3; color: #4b5563;
      overflow-wrap: break-word;
  }
  div.stat .stat-value {
      font-size: clamp(1.1rem, 2.6vw, 1.5rem); font-weight: 600;
      line-height: 1.2; color: #111827; margin-top: 0.15rem;
      overflow-wrap: break-word;
  }
  div.stat .stat-sub {
      font-size: 0.8rem; line-height: 1.3; color: #6b7280; margin-top: 0.15rem;
      overflow-wrap: break-word;
  }
  span.stat-help {
      border-bottom: 1px dotted #9ca3af; cursor: help;
  }

  /* Only widen the sidebar when there is room for it to spare. */
  @media (min-width: 1200px) {
      section[data-testid="stSidebar"] { width: 22rem !important; }
  }
</style>
"""


def page_setup(title: str, icon: str = "📈") -> None:
    st.set_page_config(page_title=f"{title} · S&P 500 State Explorer",
                       page_icon=icon, layout="wide")
    st.markdown(NOTE_CSS, unsafe_allow_html=True)


def missing_data_stop() -> None:
    st.error(
        "The processed data files are not present. Run `make data` and then "
        "`make model` to build them, and reload this page."
    )
    st.stop()


def footer(controls: Controls | None = None) -> None:
    """Manifest provenance plus the disclaimer, on every page."""
    manifest = load_manifest()
    bits: list[str] = []
    if manifest:
        sample = manifest.get("sample", {})
        retrieved = manifest.get("data_retrieved", {})
        gspc = retrieved.get("^GSPC", "unknown")
        bits.append(f"Price data through **{sample.get('last_return', '?')}** "
                    f"(retrieved {gspc})")
        bits.append(f"models fit **{manifest.get('built_at', '?')[:10]}**")
        commit = manifest.get("git_commit", "")
        if commit and commit != "unknown":
            bits.append(f"commit `{commit[:10]}`")
        versions = manifest.get("versions", {})
        if versions:
            bits.append(
                "python " + versions.get("python", "?")
                + ", pandas " + versions.get("pandas", "?")
                + ", arch " + versions.get("arch", "?")
            )
    if controls is not None:
        bits.append(
            f"current settings: N={controls.trend_memory_label}, "
            f"vol threshold {controls.vol_threshold_pct}th, h={controls.horizon_label}, "
            f"crash {controls.crash_threshold_pct}%, {controls.vol_source_label}"
        )
    st.markdown(
        f"<div class='disclaimer'>{' · '.join(bits)}<br><br>{C.DISCLAIMER}</div>",
        unsafe_allow_html=True,
    )
    warnings = (load_manifest() or {}).get("warnings") or []
    if warnings:
        with st.expander(f"Build warnings recorded in the manifest ({len(warnings)})"):
            for w in warnings:
                st.markdown(f"- {w}")


def outcome_display_table(table: pd.DataFrame, crash_threshold_pct: int) -> pd.DataFrame:
    """Format an outcome table for display, for four or eight states alike.

    Shared so the four-state and eight-state views cannot drift apart in
    rounding or column order.
    """
    display = table.copy()
    display["State"] = [
        "All days" if s == "all days" else C.state_label(s) for s in display["state"]
    ]
    display["Share of days"] = display["share"].map(lambda v: f"{v * 100:.0f}%")
    display["Median return"] = display["ret_median_pct"].map(lambda v: f"{v:+.1f}%")
    display["10th-90th pct return"] = [
        f"{lo:+.0f}% to {hi:+.0f}%"
        for lo, hi in zip(display["ret_p10_pct"], display["ret_p90_pct"])
    ]
    display["Median worst fall"] = display["dd_median_pct"].map(lambda v: f"-{v:.1f}%")
    display["90th pct worst fall"] = display["dd_p90_pct"].map(lambda v: f"-{v:.1f}%")
    display[f"P(fall {crash_threshold_pct}%+)"] = display["crash_rate"].map(
        lambda v: f"{v * 100:.1f}%"
    )
    display["90% interval"] = [
        f"{lo * 100:.1f}-{hi * 100:.1f}%"
        for lo, hi in zip(display["crash_rate_lo"], display["crash_rate_hi"])
    ]
    display["Distinct episodes"] = [
        f"{n}" + ("  ⚠" if thin else "")
        for n, thin in zip(display["n_episodes"], display["thin"])
    ]
    display["Days"] = display["n_days"].map(lambda v: f"{v:,}")
    return display[[
        "State", "Share of days", "Days", "Median return", "10th-90th pct return",
        "Median worst fall", "90th pct worst fall",
        f"P(fall {crash_threshold_pct}%+)", "90% interval", "Distinct episodes",
    ]]


def thin_cell_warning(table: pd.DataFrame) -> None:
    thin = table[table.get("thin", False) == True]  # noqa: E712
    if len(thin):
        names = ", ".join(C.state_label(s) for s in thin["state"])
        min_eps = C.settings()["report"]["min_episodes_flag"]
        st.warning(
            f"**Thin evidence — {len(thin)} of {len(table) - 1} cells.** {names} rest "
            f"on fewer than {min_eps} distinct drawdown episodes. Treat those rows as "
            "indicative of very little: the day counts look large only because "
            "overlapping windows reuse the same few episodes."
        )
