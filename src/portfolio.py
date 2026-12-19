"""Simulate sector portfolios with close-to-close returns."""

from dataclasses import dataclass
from numbers import Integral

import pandas as pd

from .market_data import MarketData


@dataclass(frozen=True)
class PortfolioBacktest:
    """Daily observations in fractions, with growth starting at 1."""

    growth: pd.Series
    daily_returns: pd.Series
    sector_returns: pd.DataFrame
    opening_weights: pd.DataFrame
    sector_contributions: pd.DataFrame


@dataclass(frozen=True)
class PriorYearWinnersBacktest:
    """Daily portfolio results, yearly selections, and sector returns by calendar year."""

    portfolio: PortfolioBacktest
    selections: pd.DataFrame
    annual_sector_returns: pd.DataFrame


def backtest_equal_weight(market_data: MarketData) -> PortfolioBacktest:
    """Start at the first month-end close and rebalance at each month-end close."""
    month_ends = market_data.benchmark_weights.index
    sectors = market_data.benchmark_weights.columns
    target_weights = pd.DataFrame(1 / len(sectors), index=month_ends, columns=sectors)
    return _backtest(market_data.daily_levels[sectors], target_weights)


def backtest_prior_year_winners(market_data: MarketData, top_n: int = 3) -> PriorYearWinnersBacktest:
    """Rank calendar-year returns, then buy equal weights at the next trading close."""
    sectors = market_data.benchmark_weights.columns
    if isinstance(top_n, bool) or not isinstance(top_n, Integral) or not 1 <= top_n <= len(sectors):
        raise ValueError(f"Choose a whole number of sectors from 1 to {len(sectors)}.")

    sector_levels = market_data.daily_levels[sectors]
    month_ends = market_data.benchmark_weights.index
    december_closes = month_ends[month_ends.month == 12]
    # Alphabetical order breaks ties consistently in both selections and realized ranks.
    year_end_levels = sector_levels.loc[december_closes].sort_index(axis=1)
    annual_returns = year_end_levels.pct_change(fill_method=None).iloc[1:]
    annual_returns = annual_returns.loc[december_closes[1:].year == december_closes[:-1].year + 1]

    targets = {}
    selections = []
    for signal_close, returns in annual_returns.iterrows():
        next_session = sector_levels.index.searchsorted(signal_close, side="right")
        if next_session == len(sector_levels):
            break

        rebalance_close = sector_levels.index[next_session]
        winners = returns.nlargest(top_n)
        targets[rebalance_close] = pd.Series(1 / top_n, index=winners.index).reindex(sectors, fill_value=0)
        selections.append(
            winners.rename("Prior-year return").rename_axis("Sector").reset_index().assign(
                **{
                    "Holding year": rebalance_close.year,
                    "Signal close": signal_close,
                    "Rebalance close": rebalance_close,
                    "Prior-year rank": range(1, top_n + 1),
                }
            )
        )

    if not targets or next(iter(targets)) == sector_levels.index[-1]:
        raise ValueError("The strategy needs a full calendar year of returns and two later trading closes.")

    # Holding-year ranks describe what happened later and play no role in target weights.
    annual_sector_returns = annual_returns.set_axis(annual_returns.index.year.rename("Year"))
    ranks = annual_sector_returns.rank(axis=1, method="first", ascending=False)
    ranks = ranks.rename_axis(index="Holding year", columns="Sector").stack().rename("Holding-year rank")
    selection_history = pd.concat(selections, ignore_index=True).join(ranks, on=["Holding year", "Sector"])
    target_weights = pd.DataFrame.from_dict(targets, orient="index").rename_axis(sector_levels.index.name)
    return PriorYearWinnersBacktest(
        portfolio=_backtest(sector_levels, target_weights),
        selections=selection_history,
        annual_sector_returns=annual_sector_returns,
    )


def _backtest(sector_levels: pd.DataFrame, target_weights: pd.DataFrame) -> PortfolioBacktest:
    sector_levels = sector_levels.loc[target_weights.index[0]:]
    rebalance_levels = sector_levels.loc[target_weights.index].reindex(sector_levels.index, method="ffill")
    daily_targets = target_weights.reindex(sector_levels.index, method="ffill")

    # Track each sector's value per portfolio dollar at the last rebalance.
    closing_values = sector_levels.div(rebalance_levels) * daily_targets
    # A rebalance happens after that day's return; the new weights apply the next day.
    opening_values = closing_values.shift().iloc[1:]
    opening_weights = opening_values.div(opening_values.sum(axis=1), axis=0)

    sector_returns = sector_levels.pct_change(fill_method=None).iloc[1:]
    sector_contributions = opening_weights * sector_returns
    daily_returns = sector_contributions.sum(axis=1).rename("Portfolio")
    growth = (1 + daily_returns).cumprod().reindex(sector_levels.index, fill_value=1.0)

    return PortfolioBacktest(
        growth=growth,
        daily_returns=daily_returns,
        sector_returns=sector_returns,
        opening_weights=opening_weights,
        sector_contributions=sector_contributions,
    )
