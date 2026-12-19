"""Render the research notebook's two Results sections using synthetic data."""

from . import reporting
from .attribution import sector_allocation
from .performance import compare_performance
from .portfolio import backtest_equal_weight, backtest_prior_year_winners
from .synthetic_data import make_synthetic_market_data


def make_synthetic_reports() -> tuple[str, str]:
    """Use the same strategy settings, calculations and reports as the research notebook."""
    market_data = make_synthetic_market_data()
    benchmark = market_data.daily_levels["S&P 500"]
    annual_risk_free_rate = 0.0
    top_n = 3

    portfolio = backtest_equal_weight(market_data)
    comparison = compare_performance(
        portfolio.growth, benchmark, annual_risk_free_rate=annual_risk_free_rate
    )
    allocation_effects = sector_allocation(market_data, portfolio, comparison)

    winners = backtest_prior_year_winners(market_data, top_n=top_n)
    winners_comparison = compare_performance(
        winners.portfolio.growth, benchmark, annual_risk_free_rate=annual_risk_free_rate
    )
    sector_ranks = winners.annual_sector_returns.rank(axis=1, method="average", ascending=False)
    prior_year_ranks = sector_ranks.set_axis(sector_ranks.index + 1)
    holding_years = sector_ranks.index.intersection(prior_year_ranks.index)
    rank_ic = sector_ranks.loc[holding_years].corrwith(prior_year_ranks.loc[holding_years], axis=1)
    rank_ic = rank_ic.rename("Rank IC").rename_axis("Holding year")

    return (
        reporting.strategy_report(
            market_data, portfolio, comparison, allocation_effects,
            annual_risk_free_rate=annual_risk_free_rate, synthetic=True,
        ),
        reporting.prior_year_winners_report(
            winners_comparison, top_n=top_n, annual_risk_free_rate=annual_risk_free_rate,
            rank_ic=rank_ic, synthetic=True,
        ),
    )
