"""Explain the portfolio's benchmark-relative return using sector weights."""

import pandas as pd

from .market_data import MarketData
from .performance import PerformanceComparison
from .portfolio import PortfolioBacktest


BENCHMARK_RESIDUAL = "Benchmark residual"


def sector_allocation(
    market_data: MarketData,
    portfolio: PortfolioBacktest,
    comparison: PerformanceComparison,
) -> pd.Series:
    """Return linked Brinson–Fachler sector effects and an index residual in fractions."""
    closes = comparison.monthly_cumulative_returns.index
    starts, ends = closes[:-1], closes[1:]
    snapshots = market_data.benchmark_weights
    levels = market_data.daily_levels[snapshots.columns]
    start_levels = levels.loc[starts]
    sector_returns = levels.loc[ends].set_axis(starts).div(start_levels).sub(1)

    # The next session uses the weights held just after the preceding close.
    portfolio_weights = portfolio.opening_weights.set_axis(portfolio.growth.index[:-1]).loc[starts]
    snapshot_dates = snapshots.index[snapshots.index.get_indexer(starts, method="pad")]
    snapshot_weights = snapshots.loc[snapshot_dates].set_axis(starts)
    benchmark_values = snapshot_weights * start_levels.div(levels.loc[snapshot_dates].set_axis(starts))
    benchmark_weights = benchmark_values.div(benchmark_values.sum(axis=1), axis=0)

    reconstructed_return = (benchmark_weights * sector_returns).sum(axis=1)
    relative_sector_returns = sector_returns.sub(reconstructed_return, axis=0)
    effects = ((portfolio_weights - benchmark_weights) * relative_sector_returns).set_axis(ends)
    effects[BENCHMARK_RESIDUAL] = comparison.monthly_returns["Gap"] - effects.sum(axis=1)

    # Link each interval's return gap using portfolio growth before it and benchmark growth after it.
    # This telescopes to the difference between the two cumulative growth paths.
    growth = 1 + comparison.monthly_cumulative_returns
    portfolio_before = growth.loc[starts, "Portfolio"].set_axis(ends)
    benchmark_after = growth["S&P 500"].iloc[-1] / growth.loc[ends, "S&P 500"]
    return effects.mul(portfolio_before * benchmark_after, axis=0).sum().rename("Effect")
