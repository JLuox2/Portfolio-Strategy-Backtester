from math import sqrt
from statistics import mean, stdev

import pandas as pd
import pytest

from src.attribution import BENCHMARK_RESIDUAL, sector_allocation
from src.market_data import MarketData
from src.performance import compare_performance
from src.portfolio import backtest_equal_weight, backtest_prior_year_winners


def test_month_end_return_uses_drifted_weights_before_rebalancing():
    dates = pd.to_datetime(["2025-12-31", "2026-01-02", "2026-01-30", "2026-02-02", "2026-02-27"])
    levels = pd.DataFrame(
        {"Energy": [100, 120, 120, 132, 144], "Utilities": [100, 100, 80, 80, 80]},
        index=dates,
    )
    month_ends = dates[[0, 2, 4]]
    benchmark_weights = pd.DataFrame({"Energy": 0.7, "Utilities": 0.3}, index=month_ends)
    market_data = MarketData(levels, benchmark_weights, month_ends.to_series())

    portfolio = backtest_equal_weight(market_data)

    assert portfolio.opening_weights.loc[dates[2]].tolist() == pytest.approx([6 / 11, 5 / 11])
    assert portfolio.sector_contributions.loc[dates[2]].tolist() == pytest.approx([0, -1 / 11])
    assert portfolio.opening_weights.loc[dates[3]].tolist() == pytest.approx([0.5, 0.5])
    assert portfolio.growth.tolist() == pytest.approx([1, 1.1, 1, 1.05, 1.1])


def test_prior_year_winners_use_completed_returns_and_trade_at_the_next_close():
    dates = pd.to_datetime([
        "2019-12-31", "2020-12-31", "2021-01-04", "2021-01-05", "2021-06-30",
        "2021-12-31", "2022-01-03", "2022-01-04",
    ])
    levels = pd.DataFrame(
        {
            "Utilities": [100, 100, 100, 100, 150, 200, 160, 176],
            "Energy": [100, 120, 180, 198, 210, 150, 180, 180],
            "Technology": [100, 120, 120, 108, 100, 120, 120, 120],
        },
        index=dates,
    )
    month_ends = dates[[0, 1, 3, 4, 5, 7]]
    weights = pd.DataFrame(1 / 3, index=month_ends, columns=levels.columns)
    market_data = MarketData(levels, weights, month_ends.to_series())

    result = backtest_prior_year_winners(market_data, top_n=2)
    portfolio = result.portfolio
    selections = result.selections

    assert selections["Sector"].tolist() == ["Energy", "Technology", "Utilities", "Energy"]
    assert selections["Signal close"].tolist() == [dates[1]] * 2 + [dates[5]] * 2
    assert selections["Prior-year return"].tolist() == pytest.approx([0.20, 0.20, 1.0, 0.25])
    assert selections["Holding-year rank"].iloc[:2].tolist() == [2, 3]
    assert selections["Holding-year rank"].iloc[2:].isna().all()
    assert result.annual_sector_returns.index.tolist() == [2020, 2021]
    assert result.annual_sector_returns.loc[2021].to_dict() == pytest.approx(
        {"Energy": 0.25, "Technology": 0, "Utilities": 1.0}
    )
    assert portfolio.growth.index[0] == dates[2]
    assert portfolio.growth.loc[dates[2]] == pytest.approx(1)
    assert portfolio.daily_returns.loc[dates[3]] == pytest.approx(0)
    assert portfolio.opening_weights.loc[dates[6]].tolist() == pytest.approx([0, 5 / 11, 6 / 11])
    assert portfolio.daily_returns.loc[dates[6]] == pytest.approx(1 / 11)
    assert portfolio.opening_weights.loc[dates[7]].tolist() == pytest.approx([0.5, 0.5, 0])
    assert portfolio.daily_returns.loc[dates[7]] == pytest.approx(0.05)


def test_daily_gap_extremes_preserve_swings_between_monthly_closes():
    dates = pd.to_datetime(["2025-12-31", "2026-01-12", "2026-01-22", "2026-01-30"])
    portfolio_growth = pd.Series([1, 1.08, 0.92, 1], index=dates)
    benchmark_levels = pd.Series([100, 102, 98, 100], index=dates)

    comparison = compare_performance(portfolio_growth, benchmark_levels)

    assert comparison.monthly_cumulative_returns.index.equals(dates[[0, -1]])
    assert comparison.monthly_returns["Gap"].tolist() == [0]
    assert comparison.gap_extremes["Trading close"].tolist() == list(dates[1:3])
    assert comparison.gap_extremes["Gap"].tolist() == pytest.approx([0.06, -0.06])
    assert comparison.outperformance_counts.loc["Trading closes (cumulative)"].to_dict() == {
        "Ahead": 1, "Behind": 1, "Tied": 1, "Total": 3,
    }
    assert comparison.outperformance_counts.loc["Full months (individual returns)"].to_dict() == {
        "Ahead": 0, "Behind": 0, "Tied": 1, "Total": 1,
    }
    assert not comparison.calendar_year_returns["Full year"].any()


def test_comparison_rebases_to_selected_start_and_includes_partial_final_month():
    dates = pd.to_datetime(["2026-01-16", "2026-01-20", "2026-01-30", "2026-02-04", "2026-02-05"])
    portfolio_growth = pd.Series([1, 1.25, 1.5, 1, 2], index=dates)
    benchmark_levels = pd.Series([100, 100, 110, 110, 105], index=dates)

    comparison = compare_performance(portfolio_growth, benchmark_levels, "2026-01-18", "2026-02-04")

    assert comparison.monthly_cumulative_returns.index.equals(dates[1:4])
    assert comparison.monthly_cumulative_returns["Portfolio"].tolist() == pytest.approx([0, 0.2, -0.2])
    assert comparison.monthly_returns["Portfolio"].tolist() == pytest.approx([0.2, -1 / 3])
    assert comparison.monthly_returns["Gap"].tolist() == pytest.approx([0.1, -1 / 3])
    assert comparison.outperformance_counts.loc["Full months (individual returns)", "Total"] == 0


def test_calendar_year_returns_include_partial_years_at_both_ends():
    dates = pd.to_datetime(["2023-07-03", "2023-12-29", "2024-12-31", "2025-12-12", "2025-12-31"])
    portfolio_growth = pd.Series([1, 1.1, 1.32, 1.188, 1.2], index=dates)
    benchmark_levels = pd.Series([100, 105, 115.5, 121.275, 120], index=dates)

    comparison = compare_performance(portfolio_growth, benchmark_levels, end="2025-12-12")
    yearly_returns = comparison.calendar_year_returns

    assert yearly_returns.index.tolist() == [2023, 2024, 2025]
    assert yearly_returns["Start close"].tolist() == list(dates[:3])
    assert yearly_returns["End close"].tolist() == list(dates[1:4])
    assert yearly_returns["Full year"].tolist() == [False, True, False]
    assert yearly_returns["Portfolio"].tolist() == pytest.approx([0.10, 0.20, -0.10])
    assert yearly_returns["S&P 500"].tolist() == pytest.approx([0.05, 0.10, 0.05])
    assert yearly_returns["Gap"].tolist() == pytest.approx([0.05, 0.10, -0.15])


def test_risk_metrics_use_the_selected_closes_and_cash_rate():
    dates = pd.to_datetime(
        ["2023-12-28", "2023-12-29", "2024-06-20", "2024-06-21", "2024-06-24", "2024-12-30"]
    )
    portfolio_growth = pd.Series([200, 100, 120, 120, 90, 144], index=dates)
    benchmark_levels = pd.Series([90, 100, 101, 102, 103, 110], index=dates)

    metrics = compare_performance(
        portfolio_growth, benchmark_levels, start=dates[1], annual_risk_free_rate=0.05
    ).risk_metrics

    cash_return = 1.05 ** (1 / 252) - 1
    excess_returns = [value - cash_return for value in [0.20, 0.0, -0.25, 0.60]]
    expected_sharpe = sqrt(252) * mean(excess_returns) / stdev(excess_returns)
    assert metrics.loc["Portfolio", "Sharpe ratio"] == pytest.approx(expected_sharpe)
    assert metrics["Annualized return"].tolist() == pytest.approx(
        [1.44 ** (365.25 / 367) - 1, 1.10 ** (365.25 / 367) - 1]
    )
    assert metrics["Max drawdown"].tolist() == pytest.approx([-0.25, 0.0])
    assert metrics.loc["Portfolio", "Drawdown peak"] == dates[3]
    assert metrics.loc["Portfolio", "Drawdown trough"] == dates[4]
    assert metrics.loc["S&P 500", ["Drawdown peak", "Drawdown trough"]].isna().all()


def test_risk_metrics_handle_short_windows_and_constant_returns():
    dates = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"])
    portfolio_growth = pd.Series([100, 50, 25], index=dates)
    benchmark_levels = pd.Series([100, 100, 101], index=dates)

    metrics = compare_performance(portfolio_growth, benchmark_levels).risk_metrics
    assert metrics["Annualized return"].isna().all()
    assert pd.isna(metrics.loc["Portfolio", "Sharpe ratio"])
    assert pd.notna(metrics.loc["S&P 500", "Sharpe ratio"])
    assert metrics.loc["Portfolio", "Max drawdown"] == pytest.approx(-0.75)
    assert metrics.loc["Portfolio", "Drawdown peak"] == dates[0]

    two_close_metrics = compare_performance(portfolio_growth, benchmark_levels, end=dates[1]).risk_metrics
    assert two_close_metrics["Sharpe ratio"].isna().all()


def test_linked_sector_allocation_uses_drifted_weights_and_reconciles_to_published_index():
    dates = pd.to_datetime(["2025-01-31", "2025-02-10", "2025-02-28", "2025-03-10"])
    month_ends = dates[[0, 2, 3]]
    levels = pd.DataFrame(
        {
            "Energy": [100, 120, 132, 158.4],
            "Utilities": [100, 100, 100, 90],
            "S&P 500": [100, 105, 107, 110],
        },
        index=dates,
    )
    weights = pd.DataFrame({"Energy": [0.25, 0.4, 0.4], "Utilities": [0.75, 0.6, 0.6]}, index=month_ends)
    market_data = MarketData(levels, weights, month_ends.to_series())
    portfolio = backtest_equal_weight(market_data)
    comparison = compare_performance(portfolio.growth, levels["S&P 500"], start=dates[1])

    effects = sector_allocation(market_data, portfolio, comparison)

    first_benchmark_return = (2 / 7) * 0.1
    first_energy = (6 / 11 - 2 / 7) * (0.1 - first_benchmark_return)
    second_benchmark_return = 0.4 * 0.2 + 0.6 * -0.1
    second_energy = (0.5 - 0.4) * (0.2 - second_benchmark_return)
    first_factor = 110 / 107
    second_factor = 1 + (6 / 11) * 0.1
    assert effects["Energy"] == pytest.approx(first_energy * first_factor + second_energy * second_factor)
    expected_residual = (
        (first_benchmark_return - (107 / 105 - 1)) * first_factor
        + (second_benchmark_return - (110 / 107 - 1)) * second_factor
    )
    assert effects[BENCHMARK_RESIDUAL] == pytest.approx(expected_residual)
    assert effects.sum() == pytest.approx(comparison.daily_cumulative_returns["Gap"].iloc[-1])
