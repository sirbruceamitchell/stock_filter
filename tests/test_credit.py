"""The credit axis (CLAUDE.md §10; DECISIONS.md C1-C9).

Three things have to hold, and the first is the one that matters most:

1. **No look-ahead, including the publication lag.** FRED's monthly Moody's
   yields are averages of the month they are stamped on, so using them at face
   value would hand the filter up to a month of the future at exactly the dates
   this report is about. The lag is tested directly (what does the filter know
   on a given day?) and structurally (truncation invariance).
2. **The eight-state partition is still a partition.** The base-rate identity
   must hold across eight cells for every control combination, and the counts
   must add up.
3. **The credit-gated rule variants bracket the base rule** by construction:
   A can never be out of equities on a day the base rule is in, and B can never
   be in on a day the base rule is out.
"""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest

from src import backtest as B
from src import config as C
from src import data as D
from src import kalman as K
from src import outcomes as O
from src import states as S

CUT_DATES = ("1935-06-28", "1962-07-16", "1987-12-31", "2008-03-10", "2019-06-28")
THRESHOLDS = list(C.control("credit_threshold_pct")["options"])
WINDOWS = list(C.control("credit_percentile_window")["options"].values())


@pytest.fixture(scope="module")
def spread(daily) -> pd.Series:
    col = f"credit_{C.default_controls()['credit_source']}"
    if col not in daily:
        pytest.skip("credit spread not in daily.parquet; run `make model`")
    return daily[col].astype("float64")


# ------------------------------------------------------------- publication lag

def test_monthly_figure_is_an_average_of_its_own_month():
    """The premise behind the lag: the stamp is not a point observation.

    If this ever fails, FRED has changed what the series means and the lag in
    ``_publish_monthly`` needs revisiting rather than being trusted.
    """
    try:
        monthly = (D.load_fred("BAA") - D.load_fred("AAA")).dropna()
        dbaa, daaa = D.load_fred("DBAA").dropna(), D.load_fred("DAAA").dropna()
    except FileNotFoundError:
        pytest.skip("credit series not cached; run `make data`")

    daily_avg = (dbaa - daaa).dropna().resample("MS").mean()
    both = pd.concat({"m": monthly, "d": daily_avg}, axis=1).dropna()
    assert len(both) > 400
    assert (both["m"] - both["d"]).abs().max() < 0.05


def test_spread_in_force_never_uses_an_unfinished_month(daily):
    """October 1929's average must not be readable during October 1929."""
    try:
        raw = (D.load_fred("BAA") - D.load_fred("AAA")).dropna()
    except FileNotFoundError:
        pytest.skip("credit series not cached; run `make data`")
    aligned, _ = D.credit_spread(daily.index, "baa_aaa_m")

    for day in ("1929-10-15", "1987-10-19", "2008-09-30", "2020-03-23"):
        ts = pd.Timestamp(day)
        in_force = aligned.loc[ts]
        this_month = raw.loc[ts.to_period("M").to_timestamp()]
        prior = raw.loc[: ts.to_period("M").to_timestamp()].iloc[-2]
        assert in_force == pytest.approx(prior), (
            f"{day}: the filter holds {in_force}, expected the previous month's "
            f"{prior} (this month's own average is {this_month})"
        )


def test_every_aligned_value_predates_the_day_it_is_used_on(daily):
    """Structural: each observation's publication date is in its own past."""
    try:
        raw = (D.load_fred("BAA") - D.load_fred("AAA")).dropna()
    except FileNotFoundError:
        pytest.skip("credit series not cached; run `make data`")
    aligned, _ = D.credit_spread(daily.index, "baa_aaa_m")
    ok = aligned.dropna()
    # For each day, the value in force must appear among months already ended.
    sample = ok.index[::250]
    for ts in sample:
        available = raw.loc[: ts - pd.offsets.MonthBegin(1)]
        assert len(available), ts
        assert ok.loc[ts] in set(available.to_numpy()), ts


@pytest.mark.parametrize("cut", CUT_DATES)
@pytest.mark.parametrize("window", WINDOWS)
def test_credit_series_are_truncation_invariant(daily, spread, cut, window):
    """Recomputing on truncated data changes nothing at or before the cut."""
    full_pct = S.credit_percentile(spread, window=window)
    full_leg = S.credit_leg(full_pct, 80)

    cut_spread = spread.loc[:cut]
    cut_pct = S.credit_percentile(cut_spread, window=window)
    cut_leg = S.credit_leg(cut_pct, 80)

    a, b = full_pct.loc[:cut], cut_pct
    assert len(a) == len(b)
    pd.testing.assert_series_equal(a.dropna(), b.dropna(), atol=0, rtol=0)
    pd.testing.assert_series_equal(
        full_leg.loc[:cut].dropna(), cut_leg.dropna(), atol=0, rtol=0
    )


def test_alignment_is_independent_of_the_trading_calendar_tail(daily, spread):
    """Aligning onto a shorter index must not shift earlier values."""
    short = daily.index[daily.index <= "1999-12-31"]
    full, _ = D.credit_spread(daily.index, "baa_aaa_m")
    part, _ = D.credit_spread(short, "baa_aaa_m")
    pd.testing.assert_series_equal(full.reindex(short), part, atol=0, rtol=0)


# ------------------------------------------------------------- the partition

def _state8(daily, spread, threshold, window=0, vol_threshold=80, n_days=126):
    sig, pct, sbar = C.VOL_SOURCE_COLUMNS["garch_wf"]
    kal = K.filter_drift(daily["ret"], daily[sig], daily[sbar], n_days)
    credit_pct = S.credit_percentile(spread, window=window)
    return S.classify8(
        kal.p_up, daily[pct], credit_pct, vol_threshold, threshold,
        valid=~daily["is_burnin"],
    )


@pytest.mark.parametrize(
    "threshold,horizon,crash",
    list(itertools.product(
        THRESHOLDS,
        list(C.control("horizon")["options"].values()),
        list(C.control("crash_threshold_pct")["options"]),
    )),
)
def test_eight_state_base_rate_identity(daily, spread, threshold, horizon, crash):
    """§5.5 again, over eight cells rather than four."""
    state8 = _state8(daily, spread, threshold)
    out = O.forward_outcomes(daily["close"], horizon, crash)
    table = O.outcome_table(state8, out, with_ci=False)
    weighted, base = O.base_rate_identity(table)
    assert weighted == pytest.approx(base, abs=1e-12), (
        f"credit threshold={threshold}, h={horizon}, crash={crash}"
    )


def test_eight_states_refine_the_four(daily, spread):
    """Every eight-state day carries its four-state label unchanged."""
    sig, pct, sbar = C.VOL_SOURCE_COLUMNS["garch_wf"]
    kal = K.filter_drift(daily["ret"], daily[sig], daily[sbar], 126)
    valid = ~daily["is_burnin"]
    state4 = S.classify(kal.p_up, daily[pct], 80, valid=valid)
    state8 = _state8(daily, spread, 80)

    both = pd.DataFrame({"s4": state4, "s8": state8}).dropna()
    assert len(both) > 20_000
    parents = both["s8"].astype(str).map(lambda s: C.split_state8(s)[0])
    assert (parents == both["s4"].astype(str)).all()


def test_day_counts_add_up(daily, spread):
    """The eight cells partition exactly the days the four cells cover."""
    out = O.forward_outcomes(daily["close"], 126, 20)
    state8 = _state8(daily, spread, 80)
    table = O.outcome_table(state8, out, with_ci=False)
    cells = table[table["state"] != O.BASE_ROW]
    base = table[table["state"] == O.BASE_ROW].iloc[0]
    assert int(cells["n_days"].sum()) == int(base["n_days"])
    assert cells["share"].sum() == pytest.approx(1.0, abs=1e-12)


def test_thin_cells_are_flagged_not_hidden(daily, spread):
    """The flag has to fire here — that is the whole point of C5."""
    out = O.forward_outcomes(daily["close"], 126, 20)
    table = O.outcome_table(_state8(daily, spread, 80), out, with_ci=False)
    cells = table[table["state"] != O.BASE_ROW]
    min_eps = int(C.settings()["report"]["min_episodes_flag"])
    assert (cells["thin"] == (cells["n_episodes"] < min_eps)).all()
    assert cells["thin"].sum() >= 1, (
        "eight cells over a dozen episodes should leave thin cells; if this "
        "ever passes trivially, check that episodes are being counted at all"
    )


# --------------------------------------------------------- the rule variants

@pytest.mark.parametrize("threshold", THRESHOLDS)
def test_credit_and_is_a_subset_of_the_base_rule(daily, spread, threshold):
    """Variant A can only be out of equities when the base rule also is."""
    sig, pct, sbar = C.VOL_SOURCE_COLUMNS["garch_wf"]
    kal = K.filter_drift(daily["ret"], daily[sig], daily[sbar], 126)
    credit_pct = S.credit_percentile(spread)
    base = B.rule_signal(kal.p_up, daily[pct], 80)
    tighter = B.rule_signal(
        kal.p_up, daily[pct], 80, credit_pct=credit_pct,
        credit_threshold_pct=threshold, variant="credit_and",
    )
    assert not (tighter & ~base).any()


@pytest.mark.parametrize("threshold", THRESHOLDS)
def test_credit_or_is_a_superset_of_the_base_rule(daily, spread, threshold):
    """Variant B is out whenever the base rule is, and sometimes more."""
    sig, pct, sbar = C.VOL_SOURCE_COLUMNS["garch_wf"]
    kal = K.filter_drift(daily["ret"], daily[sig], daily[sbar], 126)
    credit_pct = S.credit_percentile(spread)
    base = B.rule_signal(kal.p_up, daily[pct], 80)
    looser = B.rule_signal(
        kal.p_up, daily[pct], 80, credit_pct=credit_pct,
        credit_threshold_pct=threshold, variant="credit_or",
    )
    assert not (base & ~looser).any()


def test_missing_credit_never_forces_a_position(daily):
    """A day with no credit reading must not trigger either variant."""
    sig, pct, sbar = C.VOL_SOURCE_COLUMNS["garch_wf"]
    kal = K.filter_drift(daily["ret"], daily[sig], daily[sbar], 126)
    empty = pd.Series(np.nan, index=daily.index)
    for variant in ("credit_and", "credit_or"):
        sig_out = B.rule_signal(
            kal.p_up, daily[pct], 80, credit_pct=empty,
            credit_threshold_pct=80, variant=variant,
        )
        if variant == "credit_and":
            assert not sig_out.any(), "AND with no credit data must never exit"
        else:
            base = B.rule_signal(kal.p_up, daily[pct], 80)
            pd.testing.assert_series_equal(sig_out, base)


def test_unknown_variant_and_source_are_rejected(daily):
    with pytest.raises(ValueError, match="unknown rule variant"):
        B.rule_signal(daily["ret"], daily["ret"], 80, variant="nonsense")
    with pytest.raises(ValueError, match="unknown credit source"):
        D.credit_spread(daily.index, "nonsense")


# ------------------------------------------------------------ known history

def test_credit_was_wide_in_1932_and_2008(daily, spread):
    """§5.4's sanity check, for the credit axis."""
    pct = S.credit_percentile(spread)
    assert pct.loc["1932-06-15"] > 0.95
    assert pct.loc["2008-11-14"] > 0.90


def test_the_1930s_anchor_the_expanding_percentile(daily, spread):
    """C8's finding, pinned so it cannot be quietly lost.

    Expanding, whole post-war decades contain no credit-wide day; the ten-year
    window does not behave that way. Both are reported, so both are asserted.
    """
    valid = ~daily["is_burnin"]
    expanding = (S.credit_percentile(spread, window=0) >= 0.80).where(valid)
    rolling = (S.credit_percentile(spread, window=2520) >= 0.80).where(valid)

    by_decade_exp = expanding.groupby(expanding.index.year // 10 * 10).mean()
    assert by_decade_exp.loc[1950] == 0.0
    assert by_decade_exp.loc[1960] == 0.0
    assert expanding.mean() < 0.10

    # The windowed variant lands near the share the threshold implies.
    assert 0.15 < rolling.mean() < 0.25
