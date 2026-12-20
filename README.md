# Portfolio Strategy Backtesting

A python notebook to explore investing strategies I'm curious about - and how these portfolio's would perform against the S&P.

- [Research notebook](portfolio_comparison.ipynb) — where to find my personal entries and full project.
- [Synthetic demo](synthetic_demo.ipynb) — demoed results using synthetic data.
- [Data input guide](docs/data-format.md) — excel layout + data reqs for supplying your own market data.

## Current strategies

- **Equal-weight sectors:** invest equally across the 11 S&P 500 sectors and rebalance each month.
- **Momentum:** invest in the top-performing sectors from the preceding calendar year and rebalance annually.

Notebook compares cumulative returns and risk metrics, and explores concepts in each entry including Brinson-Fachler attribution and Rank Information Coefficient.

## Sample results

![](docs/synthetic-preview.png)

Example of results report. The [synthetic demo](synthetic_demo.ipynb) mimics the same report, with slight changes across the entries. Run individual cells for specific tables. Demos use fictional data.

## Reproducing the Analysis:

Tested with Python 3.14.10 on Windows x64.

Install Dependencies:

```bash
python -m pip install -r requirements.txt
```

- **Synthetic data:** Run `synthetic_demo.ipynb`.
- **Historical data:** Export into `data/` according to the [data input guide](docs/data-format.md) and run `portfolio_comparison.ipynb`.

Run the test suite:

```bash
python -m pytest
```

## Project Structure

- `portfolio_comparison.ipynb` — research notebook using local market data.
- `synthetic_demo.ipynb` — demonstration using simulated data.
- `src/` — shared backtesting, performance, attribution and reporting modules.
- `data/` — local market data, excluded from Git.
- `tests/` — validation of analytical calculations.

## Adding your own data

Export data in (`.xlsx`) format into `data/`.

Required inputs (USD):

- Daily total returns for the S&P 500
- Daily total returns across 11 individual sectors
- Month-end S&P 500 sector weights

Refer to the [data input guide](docs/data-format.md) for more specific conventions and formats.

Market data and generated results are kept locally and excluded from the repository.
