"""Generate fictional sector index data without reading any market-data files."""

import numpy as np
import pandas as pd

from .market_data import MarketData, SECTORS


def make_synthetic_market_data() -> MarketData:
    """Return a repeatable simulation on fictional 2029–2035 business weekdays.

    Every level and weight is generated from invented assumptions. The S&P 500
    column is a hypothetical buy-and-hold sector benchmark with arbitrary
    initial allocations; it is named to match the analysis interface. These
    future-dated observations are illustrative and represent no forecast or
    actual market calendar.
    """
    rng = np.random.default_rng(42)
    sectors = list(SECTORS)
    dates = pd.bdate_range("2029-12-01", "2035-12-31", name="date")
    year_number = dates.year - dates[0].year
    trading_days = 252

    # Invent correlated daily returns and changing annual sector trends.
    shared_returns = rng.normal(0.06 / trading_days, 0.14 / np.sqrt(trading_days), len(dates))
    sector_returns = rng.normal(0, 0.10 / np.sqrt(trading_days), (len(dates), len(sectors)))
    annual_trends = rng.normal(0, 0.09, (dates.year.nunique(), len(sectors)))
    log_returns = shared_returns[:, None] + sector_returns + annual_trends[year_number] / trading_days
    log_returns[0] = 0
    sector_levels = pd.DataFrame(100 * np.exp(log_returns.cumsum(axis=0)), index=dates, columns=sectors)

    # A fixed synthetic starting allocation drifts as the sector levels change.
    allocations = rng.uniform(1.0, 3.0, len(sectors))
    initial_weights = allocations / allocations.sum()
    sector_values = sector_levels * initial_weights
    benchmark_levels = sector_values.sum(axis=1)
    daily_weights = sector_values.div(benchmark_levels, axis=0)

    month_ends = dates.to_series().groupby(dates.to_period("M")).last()
    snapshot_dates = pd.DatetimeIndex(month_ends.array, name="date")
    daily_levels = sector_levels.copy()
    daily_levels.insert(0, "S&P 500", benchmark_levels)
    return MarketData(
        daily_levels=daily_levels,
        benchmark_weights=daily_weights.loc[snapshot_dates],
        weight_source_dates=pd.Series(snapshot_dates, index=snapshot_dates, name="Synthetic date"),
    )
