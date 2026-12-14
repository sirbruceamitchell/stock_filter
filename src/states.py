"""The states, and the continuous view behind them (CLAUDE.md §4.3, §10).

Trend is up when P(beta_t > 0) >= 0.5, i.e. when the filtered drift is above
zero at all; volatility is turbulent when sigma_t's *trailing* percentile is at
or above the threshold control. The optional third axis calls credit wide when
the Baa-Aaa spread is at or above its own trailing percentile threshold. Every
input is causal, so the label for day t is knowable at the close of day t — for
credit that is what the publication lag in :func:`src.data.credit_spread` is
for.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import STATE8_ORDER, STATE_ORDER, settings

STATE_DTYPE = pd.CategoricalDtype(categories=STATE_ORDER, ordered=False)
STATE8_DTYPE = pd.CategoricalDtype(categories=STATE8_ORDER, ordered=False)


def classify(
    p_up: pd.Series,
    vol_pct: pd.Series,
    vol_threshold_pct: float,
    valid: pd.Series | None = None,
) -> pd.Series:
    """Label each day with one of the four states.

    ``vol_threshold_pct`` is on a 0-100 scale (the control's units). Days whose
    inputs are missing — or which ``valid`` excludes, e.g. burn-in — come back
    as NaN rather than being silently bucketed.
    """
    thr = float(vol_threshold_pct) / 100.0
    up = p_up >= 0.5
    turbulent = vol_pct >= thr

    labels = pd.Series(pd.NA, index=p_up.index, dtype="object")
    ok = p_up.notna() & vol_pct.notna()
    if valid is not None:
        ok &= valid.reindex(p_up.index).fillna(False).astype(bool)

    labels[ok & ~turbulent & up] = "calm-up"
    labels[ok & turbulent & up] = "turbulent-up"
    labels[ok & ~turbulent & ~up] = "calm-down"
    labels[ok & turbulent & ~up] = "turbulent-down"
    return labels.astype(STATE_DTYPE).rename("state")


def credit_percentile(
    spread: pd.Series, min_obs: int | None = None, window: int = 0
) -> pd.Series:
    """Trailing percentile of the credit spread (§4.1's construction, C3, C8).

    ``window = 0`` (the declared default) ranks each day against the whole
    expanding history, reusing :func:`src.garch.trailing_percentile` so there is
    one expanding-rank implementation in the project. A positive ``window``
    ranks it against the trailing ``window`` trading days instead — also fully
    causal, and the honest answer to what the expanding version does to this
    particular series (DECISIONS.md C8).

    Three consequences worth stating:

    * The rank is over *trading days*, so a month whose spread sat wide
      contributes its ~21 days. That is the intended time-weighting: the
      question is "how wide is credit against how wide it has been", not
      against a calendar of month-stamps.
    * The reference distribution starts where the daily axis starts (1928), so
      the 1919-1927 monthly history is not in it. Same treatment the volatility
      axis gets, and burn-in covers the thinnest part.
    * Expanding, the 1931-33 peak of 5.6pp never recurs, so from the 1940s the
      bar is set by a market regime that is gone: whole decades contain no wide
      day at all and March 2020 ranks at the 42nd percentile. The volatility
      axis does not suffer this — vol mean-reverts, and 2020 reaches 0.999 —
      which is why credit gets the windowed alternative and vol does not.
    """
    from .garch import trailing_percentile  # local: avoids a module cycle

    if min_obs is None:
        min_obs = int(settings()["model"]["min_obs_for_percentile"])
    window = int(window)
    if window <= 0:
        return trailing_percentile(spread, min_obs=min_obs).rename("credit_pct")

    clean = spread.dropna()
    ranks = clean.rolling(window, min_periods=min_obs).rank(pct=True, method="average")
    return ranks.reindex(spread.index).rename("credit_pct")


def credit_leg(credit_pct: pd.Series, credit_threshold_pct: float) -> pd.Series:
    """Tight/wide leg from the trailing percentile, on the control's 0-100 scale."""
    thr = float(credit_threshold_pct) / 100.0
    return pd.Series(
        np.where(credit_pct >= thr, "wide", "tight"), index=credit_pct.index
    ).where(credit_pct.notna()).rename("credit_regime")


def classify8(
    p_up: pd.Series,
    vol_pct: pd.Series,
    credit_pct: pd.Series,
    vol_threshold_pct: float,
    credit_threshold_pct: float,
    valid: pd.Series | None = None,
) -> pd.Series:
    """Label each day with one of the eight trend x volatility x credit states.

    A day is labelled only when all three inputs are present and ``valid``
    admits it; otherwise NaN. Because the credit spread starts later than the
    equity series for the daily sources, whole stretches come back unlabelled
    rather than being bucketed on two axes and guessed on the third.
    """
    base = classify(p_up, vol_pct, vol_threshold_pct, valid=valid)
    leg = credit_leg(credit_pct, credit_threshold_pct)
    ok = base.notna() & leg.notna()
    combined = pd.Series(pd.NA, index=base.index, dtype="object")
    combined[ok] = base[ok].astype(str) + "-" + leg[ok].astype(str)
    return combined.astype(STATE8_DTYPE).rename("state8")


def state_shares(state: pd.Series, order: list[str] | None = None) -> pd.Series:
    """Share of classified days in each state, in the canonical order."""
    if order is None:
        order = list(
            state.dtype.categories
            if isinstance(state.dtype, pd.CategoricalDtype)
            else STATE_ORDER
        )
    counts = state.value_counts(dropna=True)
    counts = counts.reindex(order).fillna(0).astype(int)
    total = counts.sum()
    return (counts / total if total else counts * np.nan).rename("share")


def trend_leg(p_up: pd.Series) -> pd.Series:
    return pd.Series(np.where(p_up >= 0.5, "up", "down"), index=p_up.index).where(
        p_up.notna()
    ).rename("trend")


def vol_leg(vol_pct: pd.Series, vol_threshold_pct: float) -> pd.Series:
    thr = float(vol_threshold_pct) / 100.0
    return pd.Series(
        np.where(vol_pct >= thr, "turbulent", "calm"), index=vol_pct.index
    ).where(vol_pct.notna()).rename("vol_regime")


def decile_bins(series: pd.Series, n_bins: int = 10) -> pd.Series:
    """Bin a 0-1 series into equal-width bins, labelled by bin index.

    Equal-width (not equal-count) on purpose: the vol percentile is already a
    uniform-by-construction quantity, and for P(beta>0) the interesting
    structure is in the tails near 0 and 1, which quantile bins would smear.
    """
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    edges[-1] += 1e-9
    idx = np.digitize(series.to_numpy(dtype="float64"), edges[1:-1], right=False)
    out = pd.Series(idx, index=series.index, dtype="float64")
    return out.where(series.notna()).rename(f"{series.name}_bin")


def continuous_grid(
    p_up: pd.Series,
    vol_pct: pd.Series,
    value: pd.Series,
    n_bins: int = 10,
    min_count: int = 20,
    agg: str = "mean",
) -> tuple[np.ndarray, np.ndarray]:
    """Average ``value`` over a (vol percentile x P(drift>0)) decile grid.

    Returns ``(grid, counts)``, both ``n_bins x n_bins``, with rows indexed by
    vol-percentile decile and columns by P(drift>0) decile. Cells with fewer
    than ``min_count`` days are NaN — the point of the continuous view is to
    show structure the hard thresholds hide, not to invent it from four days.
    """
    vb = decile_bins(vol_pct, n_bins)
    pb = decile_bins(p_up, n_bins)
    ok = vb.notna() & pb.notna() & value.notna()
    vi = vb[ok].to_numpy(dtype=int)
    pi = pb[ok].to_numpy(dtype=int)
    vals = value[ok].to_numpy(dtype="float64")

    grid = np.full((n_bins, n_bins), np.nan)
    counts = np.zeros((n_bins, n_bins), dtype=int)
    flat = vi * n_bins + pi
    counts_flat = np.bincount(flat, minlength=n_bins * n_bins)
    counts = counts_flat.reshape(n_bins, n_bins)
    if agg == "mean":
        sums = np.bincount(flat, weights=vals, minlength=n_bins * n_bins).reshape(
            n_bins, n_bins
        )
        with np.errstate(invalid="ignore", divide="ignore"):
            grid = sums / counts
    elif agg == "median":
        order = np.argsort(flat, kind="stable")
        flat_s, vals_s = flat[order], vals[order]
        starts = np.searchsorted(flat_s, np.arange(n_bins * n_bins), side="left")
        ends = np.searchsorted(flat_s, np.arange(n_bins * n_bins), side="right")
        out = np.full(n_bins * n_bins, np.nan)
        for cell, (a, b) in enumerate(zip(starts, ends)):
            if b > a:
                out[cell] = np.median(vals_s[a:b])
        grid = out.reshape(n_bins, n_bins)
    else:
        raise ValueError(f"unknown agg {agg!r}")

    grid = np.where(counts >= min_count, grid, np.nan)
    return grid, counts
