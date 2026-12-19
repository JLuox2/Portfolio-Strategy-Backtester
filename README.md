# Portfolio Performance Attribution

A Python and Jupyter notebook project for backtesting sector investment strategies against the S&P 500 using Bloomberg historical market data.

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

3. Create a `data/` directory and add your authorized Bloomberg Excel exports. The loader expects daily USD total-return levels for the S&P 500 (`SPTR`) and its 11 sectors, along with month-end benchmark sector weights.
4. Open `portfolio_comparison.ipynb` in VS Code with the `.venv` Python kernel, then run all cells.

To run the tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Project organization

| Path | Purpose |
| --- | --- |
| `portfolio_comparison.ipynb` | Research entries, strategy settings, analysis and results |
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
- Run the notebook locally and run the tests after changes. Clear notebook outputs before committing.
- Keep any results calculated from Bloomberg data, including charts, figures, performance metrics and written findings, in the ignored `outputs/` directory or a local notebook named `*.local.ipynb`.

The repository contains analysis code and synthetic test fixtures. Raw market data and results calculated from Bloomberg data are excluded from the shared project. Each collaborator needs their own authorized data exports to run the analysis locally.
