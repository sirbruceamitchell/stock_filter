# S&P 500 State Explorer — trend × volatility

An interactive report on the state of the US stock market since 1928, along two
axes built only from information available at the time:

- **Trend** — the probability that the market's underlying drift is above zero,
  from a Kalman filter that updates daily and remembers about *N* months back.
- **Volatility** — how turbulent today is relative to its *own* history up to
  today, from a GJR-GARCH model refitted each year-end on data available then.

Cross the two and you get four states. The report shows what historically
followed each one — always against the unconditional base rate, always with a
block-bootstrap interval, and always with the number of **distinct drawdown
episodes** the figure actually rests on.

It is an educational analysis of historical data, not investment advice, and it
forecasts nothing.

---

## Quick start

```bash
make venv     # create .venv and install pinned dependencies
make data     # download and cache raw series into data/raw/ (one time)
make model    # fit everything offline -> data/processed/ + manifest.json
make test     # the validation suite
make app      # run the app at http://localhost:8501
```

`make model` takes about a minute. If `make` is not installed (it is not in the
default NixOS profile), the targets are one-liners — see the `Makefile`.

**NixOS note.** manylinux wheels need `libstdc++` at runtime. The `Makefile`
puts nix-ld's library directory on `LD_LIBRARY_PATH` automatically when it
exists; running the scripts by hand needs it set too:

```bash
export LD_LIBRARY_PATH=/run/current-system/sw/share/nix-ld/lib
```

**Always launch through `.venv/bin/streamlit`, never a bare `streamlit`.** A
`streamlit` on the system PATH is a different interpreter without this
project's dependencies, and it fails with `No module named yaml`. Without
`make`, the equivalent of `make app` is:

```bash
env LD_LIBRARY_PATH=/run/current-system/sw/share/nix-ld/lib PYTHONPATH=. \
    ./.venv/bin/streamlit run app.py
```

## How it is put together

```
app.py                 entry page: where things stand, how to use the report
pages/                 Explorer · What followed · Rule test · Findings · Methods
src/
  config.py            paths, declared settings, palette
  data.py              cached fetchers, loaders, the §3 data checks
  garch.py             GJR-GARCH(1,1)-t: walk-forward, full-sample, EWMA
  kalman.py            local-level drift filter with time-varying observation noise
  states.py            the four states and the continuous decile view
  outcomes.py          forward outcomes, episode attribution, block bootstrap
  episodes.py          drawdown episodes
  backtest.py          the illustrative rule and the parameter grid
  markov.py            2-state Markov switching cross-check
  plots.py             every figure, as a function returning a Plotly figure
  appdata.py           the app's cached data layer
  ui.py                sidebar controls, callouts, footer
scripts/
  fetch_data.py        `make data`
  build_model.py       `make model`
  fetch_fred_patient.sh  slow retry loop for a throttled connection
  render_charts.py     every figure to standalone HTML, for review or sharing
tests/                 the §5 validation suite
data/raw/              cached downloads (git-ignored)
data/processed/        committed: the deployed app reads these
```

**The app never downloads data and never fits a model.** The offline pipeline
writes `data/processed/`; the app loads those files and recomputes only the
cheap, control-dependent parts — the Kalman filter, state labels, outcome
tables, bootstrap intervals and the backtest. Both import the same functions
from `src/`, so there is one implementation of every computation.

## The validation suite

`make test` runs 455 checks in about two minutes; `make test-all` adds four slow
ones that redo the walk-forward GARCH refits over the full history.

| File | What it pins down |
|---|---|
| `test_no_lookahead.py` | Every causal series is identical when recomputed on truncated data. Includes a **negative control**: the smoothed (hindsight) drift must *fail* the same test, or the test proves nothing. |
| `test_synthetic.py` | On simulated data with known drift and known GARCH parameters, both are recovered; the filter's lag scales with *N*. |
| `test_data_checks.py` | The §3 data checks, including that a fabricated 40% day fails. |
| `test_consistency.py` | The app reproduces the pipeline's reference outputs exactly. |
| `test_known_history.py` | 1987/2008/2020 volatility spikes, the major drawdowns and their depths, Markov regimes in 2008 and in the quiet mid-1990s. |
| `test_base_rate.py` | The share-weighted conditional crash rates equal the unconditional rate, for every combination of the controls. |
| `test_app.py` | Every page loads, every control steps through all its values, re-renders stay inside the time budget. |
| `test_credit.py` | The credit axis: the monthly spread's publication lag (what the filter knew on a given day, and truncation invariance), the eight-state partition and its base-rate identity, and that the credit-gated rule variants bracket the base rule by construction. |

## Deploying

The app is a standard Streamlit app and `data/processed/` is committed, so
Community Cloud needs only the repository:

1. push this repository to GitHub;
2. on <https://share.streamlit.io>, create an app pointing at `app.py`;
3. in **Advanced settings**, set the Python version explicitly to the one this
   was built on (3.13). The pins in `requirements.txt` are recent enough that an
   older default could fail to find wheels;
4. it installs from `requirements.txt`, which must stay the *only* dependency
   file in the repo — Community Cloud picks `uv.lock`, `Pipfile`,
   `environment.yml` and `pyproject.toml` ahead of it. Use
   `requirements-lock.txt` as the record of the full transitive set, not as a
   second input;
5. restrict viewer access to invited emails in the app's settings if it should
   stay private.

Nothing private is in the repository: `config/decisions.yaml` is git-ignored and
`data/raw/` is not committed.

Things worth knowing before sending the link:

- **The data is a snapshot.** The app never downloads anything; it reads the
  committed `data/processed/`. The "as of" date in the footer only moves when
  `make data && make model` is re-run and the result is pushed.
- **One private app per account.** Community Cloud allows a single private app
  at a time, and invited viewers must sign in with the invited address.
- **Apps sleep after 12 hours without traffic.** The first visitor after that
  sees a wake button and waits a few seconds; anyone with access can wake it.
- **Resources are ample here.** Community Cloud allows up to 2.7 GB of memory;
  the committed Parquet is ~5 MB and the live recomputation is small.
- **`showErrorDetails = true`** in `.streamlit/config.toml` is good locally but
  shows a traceback to whoever is looking if the deployed app ever raises. Set
  it to `"none"` before sharing if the reader should see a plain message.
- `requirements.txt` also installs the offline-pipeline packages (`arch`,
  `statsmodels`, `yfinance`, `xlrd`, `pytest`). The app imports none of them at
  run time, so they only cost build minutes; trimming them is optional.

## Data notes

All specified series, FRED included, are cached and in use as of Wed Dec 2026-12-30 12:34:28 -0800 PST.
Earlier builds fell back to Yahoo `^IRX` for cash and to hardcoded NBER dates
for recession shading, on the belief that FRED had blocked the build machine's
IP. It had not — the cause was the custom `User-Agent` the fetchers sent:

> FRED's edge serves requests carrying a recognised client UA (`curl/8.x`,
> `python-requests/2.x`) in about 10 s per series, and tarpits unknown ones —
> no bytes, then a timeout on HTTP/1.1 and an `INTERNAL_ERROR` stream reset on
> HTTP/2. A spoofed browser UA is refused as well, so the fix is to send no UA
> override at all and let each transport use its own default. See
> `DECISIONS.md` D8.

Both fallbacks remain wired as insurance; if either is ever used again the
manifest records it and the app shows a banner. If FRED does go quiet, check
first whether anything has reintroduced a `User-Agent` header before concluding
it is a block — and `bash scripts/fetch_fred_patient.sh` is the slow retry path.

## Enabling panel 8 ("Your decisions on the map")

Deferred in this build — the collaborator's dated trades were not available. The
switch is plumbed: set `report.show_decisions_page: true` in
`config/settings.yaml` (or `SHOW_DECISIONS_PAGE=1` in the environment) and add a
git-ignored `config/decisions.yaml`:

```yaml
decisions:
  - {date: 2024-05-14, ticker: MSFT,  action: sell,             note: "sold near annual high"}
  - {date: 2024-06-03, ticker: IBM,   action: sell,             note: "sold near annual high"}
  - {date: 2024-07-01, ticker: ^GSPC, action: reduce_equities,  note: "moved largely out of equities"}
```

The page itself still needs building (`pages/6_Your_decisions.py`); `src/plots.py`
already accepts a decision overlay on the state map via `state_map(overlay=...)`.
Never commit real trade dates — the deployed app reads a public repository.

## Reading the report

Start on the **Explorer**, then **What followed**. Every chart carries a "How to
read this" note and a "What this does not show" note. The **Findings** memo is
written from the computed numbers and updates with them. **Methods** has the
equations, the sources, every modelling choice and the limitations.

`DECISIONS.md` logs every nontrivial choice made while building this, including
the ones that turned out to be wrong.

### The credit axis (phase 2)

Credit is a third state axis, on by default, so the four states become eight:
each trend × volatility state split by whether the **Baa−Aaa** spread is wide or
tight against its own past. It adds a panel on the Explorer, a split outcome
table on **What followed**, two credit-gated rule variants on **Rule test**, and
its own section in **Findings** and **Methods**.

Two things to know before reading it:

- **Eight cells over about a dozen drawdowns is thin**, and the app says so in
  place: six of eight cells fall below the episode floor at the defaults, and
  two contain no crash episode at all. Those print "no episodes" rather than a
  0.0% that could be mistaken for safety.
- **The default spread is a monthly average and arrives late.** Moody's monthly
  figure is the average of the month it is stamped on, so it reaches the filter
  only once that month ends — a median of 15 days stale. The credit leg
  therefore called March 2020 *tight* all the way down. The Explorer draws the
  unlagged daily spread over it from 1986 so the cost is visible.

The sidebar's **Credit axis** expander switches the axis off (back to four
states), changes the spread, moves the wide/tight threshold, and swaps the
percentile reference window between the declared expanding default and a 10-year
rolling alternative — see `DECISIONS.md` C8 for why that alternative exists.
