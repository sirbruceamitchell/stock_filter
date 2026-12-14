"""Panels 5-6: what followed each state, and every major drawdown."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from src import appdata as A
from src import config as C
from src import outcomes as O
from src import plots as P
from src import ui

ui.page_setup("What followed")

if not A.data_is_built():
    ui.missing_data_stop()

controls = ui.sidebar_controls()
table = A.compute_outcome_table(
    controls.vol_source, controls.trend_memory_days, controls.vol_threshold_pct,
    controls.horizon_days, controls.crash_threshold_pct,
)
boot = table.attrs.get("bootstrap", {})
credit = A.compute_credit(*controls.credit_args)

st.title("What followed each state")
st.caption(
    f"Horizon {controls.horizon_label} · crash = a fall of "
    f"{controls.crash_threshold_pct}% or more · trend memory "
    f"{controls.trend_memory_label} · turbulent above the "
    f"{controls.vol_threshold_pct}th percentile"
)

# ------------------------------------------------------------ panel 5
st.markdown("## 5 · The record, state by state")

ui.thin_cell_warning(table)

st.dataframe(
    ui.outcome_display_table(table, controls.crash_threshold_pct),
    hide_index=True,
    width="stretch",
)
st.caption(
    "The last row is the unconditional base rate over the same days — every "
    "conditional figure above it should be read against that row, and the "
    "share-weighted average of the four conditional crash rates equals it "
    "exactly. ⚠ marks a cell resting on fewer than "
    f"{C.settings()['report']['min_episodes_flag']} distinct drawdown episodes. "
    f"Intervals are {int(boot.get('level', 0.9) * 100)}% stationary block "
    f"bootstrap, {boot.get('n_boot', '?')} resamples, mean block "
    f"{boot.get('mean_block', '?')} trading days, seed {boot.get('seed', '?')}."
)

left, right = st.columns(2)
with left:
    st.plotly_chart(
        P.crash_probability_chart(
            table, controls.crash_threshold_pct, controls.horizon_label,
            title=f"P(fall of {controls.crash_threshold_pct}%+ within "
                  f"{controls.horizon_label}) by state",
        ),
        width="stretch",
        config={"displaylogo": False},
    )
with right:
    st.plotly_chart(
        P.forward_return_chart(
            table, controls.horizon_label,
            title=f"Total return over the following {controls.horizon_label}",
        ),
        width="stretch",
        config={"displaylogo": False},
    )

ui.how_to_read(
    "Left: the share of days in each state that were followed, within the "
    "horizon, by a fall of at least your crash size. The whiskers are the 90% "
    "block-bootstrap interval; the dashed line is the base rate across all days. "
    "A credit analogue: these are default rates by rating grade, with the "
    "portfolio average marked. Right: the dot is the median return that "
    "followed, the bar spans the 10th to 90th percentile — eight days in ten "
    "landed inside it.",
    "Independence. Consecutive days share nearly all of their forward window, so "
    "the day counts are not sample sizes; the episode column is closer to one. "
    "Nor is this a conditional forecast — it is the frequency with which the "
    "past, from a given state, went on to do something. The intervals cover "
    "sampling noise, not the possibility that the future differs from 1933-2026.",
)

with st.expander("Why the day counts are not the sample size"):
    st.markdown(
        f"""
Take the **{C.STATE_LABELS['turbulent-down'].lower()}** row. It may show several
hundred crash days, which sounds like strong evidence. But a single episode —
say the slide from October 2007 to March 2009 — supplies a crash day for *every*
day in the months before the fall, because each of those days had a 20% drop
inside its forward window. One episode, hundreds of "observations."

That is why the table reports **distinct episodes**: the number of separate
peak-to-trough drawdowns that actually generated those crash days. Across the
whole sample there are only about a dozen falls of 20% or more since 1928. Split
four ways, some cells are down to two or three. The bootstrap intervals widen to
reflect that, which is why some of them are nearly as wide as the gap they are
meant to measure.

Split **eight** ways, as the credit axis below does, the problem is worse rather
than different: most cells rest on one or two episodes, and two of them on none
at all. Those rows are not weak evidence, they are no evidence.
"""
    )

# ------------------------------------------- panel 5b: the credit split
if controls.credit_axis:
    if not credit.available:
        st.info(
            "The credit axis is switched on, but no credit spread is available "
            "in this build. Rerun `make data` and `make model`."
        )
    else:
        table8 = A.compute_outcome_table8(
            controls.vol_source, controls.trend_memory_days,
            controls.vol_threshold_pct, *controls.credit_args,
            controls.horizon_days, controls.crash_threshold_pct,
        )
        st.markdown("## 5b · The same record, split by credit")
        st.caption(
            f"Credit wide above the {controls.credit_threshold_pct}th percentile "
            f"of {credit.source_label.split(';')[0]} · "
            f"{controls.credit_window_label.lower()} reference window"
        )
        ui.thin_cell_warning(table8)
        st.dataframe(
            ui.outcome_display_table(table8, controls.crash_threshold_pct),
            hide_index=True,
            width="stretch",
        )
        st.plotly_chart(
            P.crash_probability_chart(
                table8, controls.crash_threshold_pct, controls.horizon_label,
                title=f"P(fall of {controls.crash_threshold_pct}%+ within "
                      f"{controls.horizon_label}) by eight-state cell",
            ),
            width="stretch",
            config={"displaylogo": False},
        )
        weighted8, base8 = O.base_rate_identity(table8)
        ui.how_to_read(
            "Each of the four states above, split into the days credit called "
            "tight and the days it called wide. Read each pair against each "
            "other, and both against the base-rate line: the question is whether "
            "knowing the credit leg changes the risk you were already looking at. "
            "The hatched bars are the wide legs.",
            "A reliable ranking. The episode count under each bar is the number "
            "of separate drawdowns behind it, and most of these cells are at one "
            "or two. The intervals are correspondingly wide — wide enough, in "
            "most pairs, to contain each other. The share-weighted average of "
            f"these eight rates is {weighted8 * 100:.2f}%, which still equals the "
            f"unconditional {base8 * 100:.2f}%: splitting finer moves risk "
            "between cells, it does not create or destroy any.",
        )

# ------------------------------------------------------------ panel 6
st.markdown("## 6 · Every major drawdown, and the state it began in")

episodes = A.compute_episodes(
    controls.vol_source, controls.trend_memory_days, controls.vol_threshold_pct,
    min_depth=0.10,
)
major = episodes[episodes["depth"] <= -0.20].copy()
minor = episodes[episodes["depth"] > -0.20].copy()


def _episode_table(frame: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame()
    out["Peak"] = frame["peak_date"].dt.strftime("%d %b %Y")
    out["Trough"] = frame["trough_date"].dt.strftime("%d %b %Y")
    out["Depth"] = frame["depth"].map(lambda v: f"{v * 100:.1f}%")
    out["Days to trough"] = frame["days_to_trough"].map(lambda v: f"{int(v):,}")
    out["Days to recover"] = [
        f"{int(v):,}" if rec else "not yet"
        for v, rec in zip(frame["days_to_recover"], frame["recovered"])
    ]
    out["State at the peak"] = [
        C.STATE_LABELS.get(s, "—") if s is not None else "—"
        for s in frame["state_at_peak"]
    ]
    out["State when it first hit -10%"] = [
        C.STATE_LABELS.get(s, "—") if s is not None else "—"
        for s in frame["state_at_cross"]
    ]
    out["Days peak to -10%"] = [
        f"{int(v):,}" if np.isfinite(v) else "—" for v in frame["days_peak_to_cross"]
    ]
    if credit.available and controls.credit_axis:
        leg = credit.frame["credit_leg"]
        out["Credit at the peak"] = [_leg_on(leg, d) for d in frame["peak_date"]]
        out["Credit at -10%"] = [
            _leg_on(leg, d) for d in frame["first_cross_date"]
        ]
    return out


def _leg_on(leg: pd.Series, when) -> str:
    """The credit leg in force on ``when`` — the last reading at or before it."""
    if when is None or pd.isna(when):
        return "—"
    prior = leg.loc[:when].dropna()
    return str(prior.iloc[-1]) if len(prior) else "—"


st.dataframe(_episode_table(major), hide_index=True, width="stretch")

turned_before = int(
    sum(1 for s in major["state_at_peak"] if s in ("calm-down", "turbulent-down"))
)
turbulent_at_cross = int(
    sum(1 for s in major["state_at_cross"] if s in ("turbulent-up", "turbulent-down"))
)
down_at_cross = int(
    sum(1 for s in major["state_at_cross"] if s in ("calm-down", "turbulent-down"))
)
st.markdown(
    f"""
Of the **{len(major)}** falls of 20% or more in this sample:

- the trend leg already read **down at the peak** in **{turned_before}** of them —
  so in the rest, the map was calling the trend up on the day the high was made;
- by the time the market was down 10%, the trend read down in
  **{down_at_cross}** and the volatility leg read turbulent in
  **{turbulent_at_cross}**.

That is the honest answer to "did the map flag trouble before, at, or after the
start?": mostly **after the start and before the worst of it**. It is a
description of conditions, not an early-warning system.
"""
)

if credit.available and controls.credit_axis:
    wide_at_peak = sum(
        1 for d in major["peak_date"]
        if _leg_on(credit.frame["credit_leg"], d) == "wide"
    )
    wide_at_cross = sum(
        1 for d in major["first_cross_date"]
        if _leg_on(credit.frame["credit_leg"], d) == "wide"
    )
    st.markdown(
        f"""
Adding the credit leg to the same question: credit read **wide at the peak** in
**{wide_at_peak}** of the {len(major)}, and wide by the time the market was down
10% in **{wide_at_cross}**. Credit is not an earlier warning than the other two
legs here — and on the default monthly series it structurally cannot be a fast
one, because the figure in force is a median of 15 days old. In March 2020 the
daily spread more than doubled while the filter still held February's average.
"""
    )

st.plotly_chart(
    P.drawdown_chart(
        major, A.load_daily()["close"],
        title="Drawdown from the prior all-time closing high",
    ),
    width="stretch",
    config={"displaylogo": False},
)
ui.how_to_read(
    "The shaded area is how far below its previous all-time closing high the "
    "index sat on each day — the experience of holding it. Markers are the "
    "troughs of the episodes in the table above.",
    "Intraday lows. Everything here is close-to-close, so depths run slightly "
    "shallower than the headline figures usually quoted for 1929 or March 2020. "
    "Recovery is also nominal and excludes dividends.",
)

with st.expander(f"Corrections of 10-20% ({len(minor)} of them)"):
    st.dataframe(_episode_table(minor), hide_index=True, width="stretch")

ui.footer(controls)
