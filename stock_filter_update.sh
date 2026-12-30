#!/bin/bash
set -euo pipefail

/home/bam/my_random_sleep 1153

cd /home/bam/stock_filter
git pull --recurse-submodules 
echo "`date`" > last_update_of_stock_filter.txt
sync

make data
sync

make model
sync

# Generate a plain-Markdown daily summary for ChatGPT / automated readers
.venv/bin/python - << 'EOF'
import json
from pathlib import Path
import pandas as pd
from src import config as C, kalman as K, outcomes as O, states as S

daily = pd.read_parquet(C.DAILY_PARQUET)
for col in daily.columns:
    if col.startswith(("sigma_", "volpct_", "sbar_", "p_high_vol", "credit_")):
        daily[col] = daily[col].astype("float64")

d = C.default_controls()
sig, pct, sbar = C.VOL_SOURCE_COLUMNS[d["vol_source"]]
kal = K.filter_drift(daily["ret"], daily[sig], daily[sbar], d["trend_memory_days"])
valid = ~daily["is_burnin"]
state = S.classify(kal.p_up, daily[pct], d["vol_threshold_pct"], valid=valid)
out = O.forward_outcomes(daily["close"], d["horizon_days"], d["crash_threshold_pct"])
tbl = O.outcome_table(state, out)

latest = state.dropna().index.max()
st_code = state.loc[latest]
s_row = tbl[tbl["state"] == st_code].iloc[0]
b_row = tbl[tbl["state"] == "all days"].iloc[0]
manifest = json.loads(C.MANIFEST_PATH.read_text())

lines = [
    f"# S&P 500 State Explorer — Daily Snapshot ({manifest.get('built_at', '?')})",
    "",
    f"- **As of (market close):** {latest:%Y-%m-%d} (S&P 500 close: {daily.loc[latest, 'close']:,.2f})",
    f"- **Current State:** {C.STATE_LABELS.get(st_code, st_code)} (`{st_code}`)",
    f"- **Trend — P(drift > 0):** {kal.p_up.loc[latest]:.2f} (annualized drift: {kal.beta_ann.loc[latest]:+.1f}% p.a.)",
    f"- **Volatility:** {daily.loc[latest, sig] * (252 ** 0.5):.1f}% p.a. ({daily.loc[latest, pct] * 100:.0f}th percentile of its own past)",
    f"- **Historical Crash Frequency ({d['crash_threshold_pct']}%+ fall within {d['horizon_label']}):** {s_row['crash_rate'] * 100:.1f}% (90% CI: {s_row['crash_rate_lo'] * 100:.1f}%–{s_row['crash_rate_hi'] * 100:.1f}%, based on {int(s_row['n_episodes'])} distinct episodes) vs. unconditional base rate {b_row['crash_rate'] * 100:.1f}%",
    f"- **Median Forward {d['horizon_label']} Return in This State:** {s_row['ret_median_pct']:+.1f}% (10th–90th pct: {s_row['ret_p10_pct']:+.1f}% to {s_row['ret_p90_pct']:+.1f}%)",
    f"- **Models fit:** {manifest.get('built_at', '?')}",
    "",
    f"*{C.DISCLAIMER}*",
]
Path("latest_summary.md").write_text("\n".join(lines) + "\n")
EOF

# 3. Capture full local timestamp with timezone offset and abbreviation
STAMP=$(date +"%a %b %Y-%m-%d %H:%M:%S %z %Z")

# 4. Update README.md "as of" line (matches either old YYYY-MM-DD or new full format)
sed -i -E "s/(All specified series, FRED included, are cached and in use as of )[^.]+(\.)/\1${STAMP}\2/" README.md

# 5. Update a tiny .py version stamp so Streamlit Cloud immediately pulls the commit
# 5. Update the Python trigger file so Streamlit Cloud pulls immediately
echo "DATA_UPDATED_AT = \"${STAMP}\"" > src/_data_stamp.py


# 6. Commit and push everything to main
git add data/processed/ README.md src/_data_stamp.py
git add -u
git commit -S -m "Update data as of ${STAMP}"
git push origin main

# Wait 5 minutes for Streamlit Cloud to pull the commit and expire the 300s cache,
# then wake the container so it is warm for 18:00 PT
sleep 300
/home/bam/stock_filter/.venv/bin/python /home/bam/stock_filter/wake_app.py

