# Portfolio Performance Attribution

A Python and Jupyter notebook research project for backtesting sector investment strategies, comparing performance and risk against the S&P 500, and explaining benchmark-relative returns through sector attribution.

- [Research notebook](portfolio_comparison.ipynb) — strategy methodology, research questions and implementation.
- [Synthetic demo](synthetic_demo.ipynb) — the research notebook's two Results sections with simulated inputs.
- [Data input guide](docs/data-format.md) — required Excel layouts and instructions for supplying your own authorized market data.

## Sample results

![Equal-weight Results report with its scorecard, return and gap chart, and expandable table headings](docs/synthetic-preview.png)

This preview is a snapshot of the equal-weight Results report. The [synthetic demo](synthetic_demo.ipynb) includes the same report layout for both strategies. Run its cells to open the full reports with expandable tables. All demonstration results use independently generated fictional data.

## Current strategies

- **Equal-weight sectors:** invest equally across the 11 S&P 500 sectors and rebalance each month.
- **Prior-year winning sectors:** invest in the top-performing sectors from the preceding calendar year and rebalance annually.

The notebook compares cumulative returns and risk metrics, presents Brinson–Fachler sector allocation attribution, and examines the persistence of sector rankings.

## Run locally

1. Install Python (the pinned dependencies were tested with Python 3.14.10 on Windows).
2. From the project directory, create a virtual environment and install the dependencies.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Open `synthetic_demo.ipynb` in VS Code with the `.venv` Python kernel and run all cells to reproduce the demonstration.
4. To use your own market data, create a `data/` directory, follow the [data input guide](docs/data-format.md), and run `portfolio_comparison.ipynb` instead.

To run the tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Project organization

| Path | Purpose |
| --- | --- |
| `portfolio_comparison.ipynb` | Research entries, strategy settings, analysis and results |
| `synthetic_demo.ipynb` | Executed demonstration using fictional data |
| `src/synthetic_data.py` | Reproducible simulation of sector index levels and benchmark weights |
| `src/synthetic_demo.py` | Runs the existing report pipeline on the synthetic inputs |
| `src/market_data.py` | Bloomberg Excel loading and validation |
| `src/portfolio.py` | Strategy and portfolio simulations |
| `src/performance.py` | Performance and risk comparisons |
| `src/attribution.py` | Sector allocation attribution |
| `src/reporting.py` | Presentation, charts and tables |
| `tests/` | Backtest and analysis tests |

## Updating the research

- Add new research entries and strategy configurations in the notebook.
- Edit `src/reporting.py` to update the appearance of the results.
- Add new Bloomberg Excel exports to `data/`. Daily export dates must not overlap, and every series must cover the same trading dates. Supply the corresponding month-end sector weights as well.
- Run the notebook locally and run the tests after changes. Clear outputs from the historical-data research notebook before committing. Saved demo outputs must come from the independent synthetic generator.
- Keep any results calculated from Bloomberg data, including charts, figures, performance metrics and written findings, in the ignored `outputs/` directory or a local notebook named `*.local.ipynb`.

The repository contains research methodology, analysis code, synthetic test fixtures and a reproducible synthetic demonstration. Raw market data and results calculated from Bloomberg data are kept in local ignored files. Each collaborator needs their own authorized exports to run the research notebook with historical market data.
