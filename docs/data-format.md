# Market data input format

The analysis uses Excel (`.xlsx`) workbooks that contain daily total-return index levels and month sector weights in USD. Official market data is meant to be supplied locally in `data/`.

Example dates and values used below do not represent actual market data, and are used to demonstrate the required format. Note the sample formats follows Bloomberg export conventions.

## 1. Export workbooks

From the root directory, create the following if it does not already exist:

```powershell
mkdir data
```
This is the directory where the workbooks will be stored in. A loader will scan the workbooks, identify them based on their contents, and combine where compatibility allows. Filenames are flexible, but better if they're intuitive. 3 types of data are necessary: sector returns (split into individual sectors), sector weights, and total benchmark return. Exports may be split across multiple workbooks due to exporting limitations, but date ranges may not overlap. The directory and data workbooks are excluded from Git.

Use stored numeric values for observations and weights. Leave out decorative rows, and ensure dates follow ISO-format (`YYYY-MM-DD`).

## 2. Daily total-return data

Export the following returns (`PX_LAST`) in this format:
- S&P 500 (`SPTR`)
- 11 market sectors

| Column A | Column B |
| --- | --- |
| Security | SPTR Index |
| Period | D |
| Currency | USD |
| Date | PX_LAST |
| 2035-01-30 | 1000.00 |
| 2035-01-31 | 1003.25 |

All 12 indices must cover the same trading dates, with one positive index value per date. Returns are calculated from changes in index levels.

## 3. Monthly sector weights data

Export one month-end weight snapshot for all 11 sectors across the same date range as the total-return data.

| Name | 2035-01-31 | 2035-02-28 |
| --- | ---: | ---: |
| S&P 500 COMM SVC | 9 | 8 |
| S&P 500 CONS DISCRET IDX | 11 | 11 |
| S&P 500 CONS STAPLES IDX | 6 | 6 |
| S&P 500 ENERGY INDEX | 5 | 6 |
| S&P 500 FINANCIALS INDEX | 15 | 14 |
| S&P 500 HEALTH CARE IDX | 12 | 12 |
| S&P 500 INDUSTRIALS IDX | 8 | 8 |
| S&P 500 INFO TECH INDEX | 22 | 23 |
| S&P 500 MATERIALS INDEX | 4 | 4 |
| S&P 500 REAL ESTATE IDX | 3 | 3 |
| S&P 500 UTILITIES INDEX | 5 | 5 |

Express weight percentages on a 0–100 scale. Each month's weights must sum to 100, within a 0.05 pp rounding tolerance. Snapshot dates must fall on or after the month's final trading day.

## 4. Required index identifiers

Security identifiers in the daily sheets may include the ` Index` suffix. Use the corresponding label in the monthly weights sheet.

| Series | Daily security identifier | Weight row label |
| --- | --- | --- |
| S&P 500 | SPTR | — |
| Communication Services | SPTRTELS | S&P 500 COMM SVC |
| Consumer Discretionary | SPTRCOND | S&P 500 CONS DISCRET IDX |
| Consumer Staples | SPTRCONS | S&P 500 CONS STAPLES IDX |
| Energy | SPTRENRS | S&P 500 ENERGY INDEX |
| Financials | SPTRFINL | S&P 500 FINANCIALS INDEX |
| Health Care | SPTRHLTH | S&P 500 HEALTH CARE IDX |
| Industrials | SPTRINDU | S&P 500 INDUSTRIALS IDX |
| Information Technology | SPTRINFT | S&P 500 INFO TECH INDEX |
| Materials | SPTRMATR | S&P 500 MATERIALS INDEX |
| Real Estate | SPTRRLST | S&P 500 REAL ESTATE IDX |
| Utilities | SPTRUTIL | S&P 500 UTILITIES INDEX |

## 5. Run the analysis locally

Ensure all 12 daily index series cover the same trading dates and have corresponding month-end weight snapshots. Include several complete calendar years for annual strategies.

Run `portfolio_comparison.ipynb`. The loader validates your data before performing any strategy calculations.

FINAL REMINDER: Keep your original workbooks, actual performance results, and research notes in local ignored paths. Public examples should use independently generated synthetic data.
