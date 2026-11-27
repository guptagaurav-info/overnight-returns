# Do stocks earn their returns while the market is closed? Overnight vs intraday returns, 2000–2026

A stock's daily return splits into two parts: overnight, from the previous close to the open, and intraday, from the open to the close. A body of research finds that most of the US equity premium has arrived overnight (Kelly and Clark, 2011), and that in the cross-section the two parts pull in opposite directions (Lou, Polk and Skouras, 2019). This project tests both on public data from January 2000 to October 2026, with the design fixed in advance: where was the return earned, can anyone capture it after costs, and is the cross-sectional pattern tradable?

## Results

- **Most of the index return came overnight.** For SPY, holding only overnight compounded at 7.1% a year and holding only intraday at 1.1%, against 8.2% for buy-and-hold; overnight accounts for 86% of the log return, with 11.2% volatility against 15.4% intraday. For QQQ it was 11.3% against −2.5%, and for IWM 13.4% against −4.3%.
- **The SPY gap is large but not statistically sharp.** The daily difference averaged 2.1 bp with a Newey-West t-statistic of 1.54, below the bar set in advance; for QQQ (t = 2.57) and IWM (t = 3.75) it clears it. Intraday SPY was negative in 2000–09 (−5.0% a year) and positive since (4.5% and 5.5%), while overnight was positive in all three eras.
- **Costs eat it.** Holding SPY only overnight means two trades a day. At 1 bp a side it earned 1.8% a year (Sharpe 0.04, against 0.40 for buy-and-hold); at 0.5 bp, 4.4% (Sharpe 0.26). For IWM, the overnight-only Sharpe after 1 bp (0.49) did beat buy-and-hold (0.38).
- **Across stocks, the overnight pattern is persistent; the trade is not.** Each month, the fifth of the 500 most traded stocks with the highest past-year overnight returns earned 27.1% a year more overnight than the lowest fifth the next month (t = 11.4, positive in 87% of months), but 24.7% a year less intraday (t = −8.2). Close to close, after costs, the spread was 0.5% a year (t = 0.16).
- **Weekends are not the source.** SPY's Monday overnight return (which spans the weekend) averaged 1.4 bp, against 3.3 bp on other nights.

Pre-registered hypotheses: H1 (SPY overnight > intraday, t > 2) rejected (t = 1.54; passes for QQQ and IWM); H2 (overnight-only SPY beats buy-and-hold on Sharpe after 1 bp a side) rejected; H3 (overnight persistence, t > 2) holds (t = 11.4); H4 (tradable close to close, t > 2) rejected (t = 0.16).

![SPY overnight vs intraday](reports/figures/spy_split.png)

## The commercial case

| Element | What it is |
|---|---|
| Who pays | Execution and trading desks at asset managers, transaction-cost-analysis vendors, ETF issuers and brokers offering extended-hours trading, wealth platforms that batch client orders |
| The problem | Most of the index return arrived while the market was closed, and the stocks with the strongest overnight clienteles reverse intraday; when an order executes, open or close, changes what it earns, yet most cost analysis measures only spread and impact |
| The product | A trade-timing diagnostic: portfolio and order-level returns split into overnight and intraday, the cost of executing at the open rather than the prior close, and a watch list of names with persistent overnight demand |
| Proof | 26.8 years of SPY, QQQ and IWM; 308 months of the 500 most traded stocks; design fixed in advance; costs from 0.5 to 2 bp a side |
| Build vs buy | 2–3 weeks on the client's fills and public open/close data; most TCA treats the open and the close as interchangeable benchmarks |
| Pricing logic | Illustrative: in the top fifth by past overnight return, the overnight drift averaged about 10 bp a day (25.9% a year over 252 days), so buying those names at the open instead of the prior close gave up about 10 bp a trade, $1m a year on $1bn of such purchases; $30–70k a year per desk |
| Adoption risk | The signal is not a stand-alone alpha (close to close, t = 0.16); its value is in timing and execution, which is a quieter sale |
| KPI | Implementation shortfall split by session; share of buy orders in high-overnight names filled at the open |

## Method

1. Data: daily open, close, volume and cash dividends for US operating companies and three index ETFs from a public mirror (checksum-pinned). A check before any result showed opens equal to the previous close on 15–21% of single-stock days before 1999, so the sample starts in January 2000.
2. Overnight return = (open + dividend) / previous close − 1 (dividends go ex at the open); intraday = close / open − 1; close-to-close = (close + dividend) / previous close − 1. Daily moves above +100% or below −90% are treated as bad prints. Holiday-only print days are dropped.
3. Index test: SPY, QQQ and IWM. Mean daily overnight and intraday returns, Newey-West t-statistics (10 lags), compound returns, Sharpe ratios over the 3-month bill, eras, and strategies that hold only overnight or only intraday, paying 0.5, 1 or 2 bp per side on two trades a day.
4. Cross-section: at each month-end from March 2001, the 500 most traded stocks (trailing 252-day dollar volume, price at least $5, 200 valid returns) are ranked into fifths by their summed daily overnight log returns over the past 252 days. Next month's overnight, intraday and close-to-close returns are measured per stock and averaged per fifth; the close-to-close spread pays 10 bp a side on names that change.
5. Tests fixed in advance (H1–H4 above), Newey-West errors (3 lags for monthly series).

```mermaid
flowchart LR
  A["US daily open, close and dividends, 2000-2026 (sha256 pinned)"] --> B["Overnight = prior close to open; intraday = open to close"]
  B --> C["SPY, QQQ, IWM: split of the return, t-tests, eras"]
  C --> D["Overnight-only and intraday-only after 0.5-2 bp a side"]
  B --> E["500 most traded stocks each month-end"]
  E --> F["Rank on trailing 12-month overnight return"]
  F --> G["Next month: overnight, intraday and close-to-close Q5 - Q1"]
  D --> H["Execution and product decision"]
  G --> H
```

## Run it

```
pip install -r requirements.txt
make ingest   # downloads the public files (~0.5 GB), checks sha256, writes the extracts
make run      # reports/metrics.json, CSVs and figures (about 1 minute)
make test
```

## Limits

- Opening prices are single prints; part of the overnight/intraday split, especially in single stocks, may reflect where the opening trade falls in the bid–ask spread rather than a change in value.
- The costs assume an investor can trade at exactly the open and the close; auction fees, market impact and taxes would add to them.
- The mirror has no delisted companies.
- Independent research on public data; not deployed; not investment advice.

## Data and licences

- Prices, dividends and profiles: [huggingface.co/datasets/defeatbeta/yahoo-finance-data](https://huggingface.co/datasets/defeatbeta/yahoo-finance-data) (ODC-BY); 3-month bill from the US Treasury par yield curve in the same mirror (public domain). Files pinned by sha256 in `configs/default.yaml`.

## References

- Kelly, M. A. and Clark, S. P. (2011), "Returns in Trading versus Non-Trading Hours: The Difference Is Day and Night," *Journal of Asset Management* 12(2).
- Lou, D., Polk, C. and Skouras, S. (2019), "A Tug of War: Overnight versus Intraday Expected Returns," *Journal of Financial Economics* 134(1), 192–213.
- Newey, W. K. and West, K. D. (1987), "A Simple, Positive Semi-Definite, Heteroskedasticity and Autocorrelation Consistent Covariance Matrix," *Econometrica* 55(3), 703–708.

Code MIT-licensed. Code, analysis, charts and text were produced with AI assistance (Claude, by Anthropic) and reviewed by Gaurav Gupta.
