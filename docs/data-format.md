# Market data input format

The analysis accepts Excel (`.xlsx`) workbooks containing daily USD total-return index levels and monthly S&P 500 sector weights. Supply your own authorized market data locally in the project's `data/` directory.

All example dates and numerical values below are fabricated to demonstrate the required format. They are abbreviated examples of the worksheet layouts and do not represent actual market observations.

## 1. Add your workbooks

From the project root, create the directory if it does not already exist.

```powershell
mkdir data
```

Put your `.xlsx` files directly in `data/`. The loader scans the worksheets in every workbook in that directory, identifies them from their contents, and combines compatible exports. Workbook filenames and worksheet names are flexible. Each daily index may have its own workbook or its own worksheet in a combined workbook. Monthly weights may also span multiple workbooks, provided their dates do not overlap. The directory and your source workbooks are excluded from Git.

Use stored numeric values for observations and weights so the Excel reader can access them. Leave out any decorative rows within the observation table and use Excel date cells or ISO-format date text (`YYYY-MM-DD`).

## 2. Daily total-return index levels

Supply one daily level series for the S&P 500 (`SPTR`) and one for each of the 11 sectors listed below. Each worksheet begins with the security identifier and contains `Period` and `Currency` metadata before the `Date` header. The loader requires a period of `D`, a currency of `USD`, and exactly one `PX_LAST` column.

This sample `SPTR` worksheet uses fabricated values.

| Column A | Column B |
| --- | --- |
| Security | SPTR Index |
| Period | D |
| Currency | USD |
| Date | PX_LAST |
| 2035-01-30 | 1000.00 |
| 2035-01-31 | 1003.25 |
| 2035-02-01 | 998.12 |

For each series, supply positive, finite index levels. Daily returns are calculated from changes in these levels. Supply the same trading dates for all 12 indices, with one observation per date for each index. The loader sorts date observations automatically and rejects duplicate or missing dates relative to the `SPTR` series.

## 3. Monthly benchmark sector weights

Supply one snapshot per month over the full date span of the daily series. The first column header must be `Name`, followed by the snapshot dates across the first row. The following rows contain the 11 sector labels and each sector's weight.

This sample monthly weights worksheet also uses fabricated values.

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

Store weights as numbers on a 0–100 scale. For example, enter `9` for a 9% allocation. Each snapshot must include all 11 sectors, with weights totaling 100 (the loader accepts a rounding difference of up to 0.05 percentage points). A snapshot may be dated on its month's last trading day or on a later calendar date within that same month. The loader rejects snapshots dated before the final trading close and aligns valid snapshots to that close.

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

Before running the notebook, make sure the dates form a continuous span of calendar months, with a weight snapshot for every month represented in the daily levels. Supply several years of complete trading history if you want to compare annual strategies. When updating the history, append the same range of new trading dates across all 12 daily series and add the matching monthly snapshots.

From the project root, open `portfolio_comparison.ipynb` and run its cells in order using the installed project environment. The market data loader validates the files before any strategy calculations run. If a workbook fails validation, the error will identify the affected file, sheet, index, or date where applicable.

Keep your original workbooks, actual performance results, and research notes in local ignored paths. Public examples should use independently generated synthetic data.
