# Data sources

Written by `make data` (`scripts/fetch_data.py`). Each raw file carries its
retrieval date in the filename and is never overwritten, so a pipeline run is
reproducible from cache with no network access.

History requested from `1927-12-30`.

| Series | Source | Cached file | Retrieved | Rows |
|---|---|---|---|---|
| gspc | `yahoo:^GSPC` | `data/raw/gspc_2027-01-02.csv` | 2027-01-02 | 24,868 |
| sp500tr | `yahoo:^SP500TR` | `data/raw/sp500tr_2027-01-02.csv` | 2027-01-02 | 9,823 |
| msft | `yahoo:MSFT` | `data/raw/msft_2027-01-02.csv` | 2027-01-02 | 10,280 |
| ibm | `yahoo:IBM` | `data/raw/ibm_2027-01-02.csv` | 2027-01-02 | 16,359 |
| intc | `yahoo:INTC` | `data/raw/intc_2027-01-02.csv` | 2027-01-02 | 11,794 |
| aapl | `yahoo:AAPL` | `data/raw/aapl_2027-01-02.csv` | 2027-01-02 | 11,606 |
| nvda | `yahoo:NVDA` | `data/raw/nvda_2027-01-02.csv` | 2027-01-02 | 7,029 |
| googl | `yahoo:GOOGL` | `data/raw/googl_2027-01-02.csv` | 2027-01-02 | 5,628 |
| goog | `yahoo:GOOG` | `data/raw/goog_2027-01-02.csv` | 2027-01-02 | 5,628 |
| amzn | `yahoo:AMZN` | `data/raw/amzn_2027-01-02.csv` | 2027-01-02 | 7,454 |
| cost | `yahoo:COST` | `data/raw/cost_2027-01-02.csv` | 2027-01-02 | 10,199 |
| irx | `yahoo:^IRX` | `data/raw/irx_2027-01-02.csv` | 2027-01-02 | 16,735 |
| fred_dtb3 | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3` | `data/raw/fred_dtb3_2027-01-02.csv` | 2027-01-02 | 19,043 |
| fred_tb3ms | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=TB3MS` | `data/raw/fred_tb3ms_2027-01-02.csv` | 2027-01-02 | 1,115 |
| fred_usrec | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=USREC` | `data/raw/fred_usrec_2027-01-02.csv` | 2027-01-02 | 2,065 |
| fred_baa | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAA` | `data/raw/fred_baa_2027-01-02.csv` | 2027-01-02 | 1,295 |
| fred_aaa | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=AAA` | `data/raw/fred_aaa_2027-01-02.csv` | 2027-01-02 | 1,295 |
| fred_dbaa | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DBAA` | `data/raw/fred_dbaa_2027-01-02.csv` | 2027-01-02 | 10,695 |
| fred_daaa | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DAAA` | `data/raw/fred_daaa_2027-01-02.csv` | 2027-01-02 | 11,478 |
| fred_dgs10 | `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS10` | `data/raw/fred_dgs10_2027-01-02.csv` | 2027-01-02 | 16,957 |
| shiller_ie_data | `https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/ie_data.xls` | `data/raw/shiller_ie_data_2027-01-02.xls` | 2027-01-02 | n/a |

## Notes

- **Pre-1957 S&P values** are the S&P 90 / predecessor composite spliced by the
  data vendor, not the 500-stock index. Treated as one continuous series here;
  flagged in Methods.
- **`^GSPC` closes are price-index levels: dividends are excluded.** Both the
  strategy and buy-and-hold in panel 7 are computed on the price index, so the
  comparison is internally consistent; `^SP500TR` (1988+) is shown as a
  cross-check of how much the dividend omission matters.
- **Real market closures** that look like data gaps: the March 1933 bank
  holiday and the 11-14 September 2001 closure. Both are on the known-gap list
  in `src/data.py`, so the gap check passes while still reporting them.
- **Cash return** splices FRED `DTB3` (daily, 1954+) with `TB3MS` (monthly,
  1934+); before 1934 cash earns zero.
- FRED CSVs need no API key: `https://fred.stlouisfed.org/graph/fredgraph.csv?id=SERIES`.
