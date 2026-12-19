import pandas as pd
import pytest

from src.attribution import BENCHMARK_RESIDUAL, sector_allocation
from src.performance import compare_performance
from src.portfolio import backtest_equal_weight, backtest_prior_year_winners
from src.reporting import prior_year_winners_report, strategy_report
from src.synthetic_data import make_synthetic_market_data


def test_synthetic_demo_is_repeatable_without_market_workbooks(monkeypatch):
    def unexpected_workbook_read(*args, **kwargs):
        pytest.fail("The synthetic demonstration must never load local market data.")

    monkeypatch.setattr("src.market_data.load_market_data", unexpected_workbook_read)
    monkeypatch.setattr("src.market_data.load_workbook", unexpected_workbook_read)

    market_data = make_synthetic_market_data()
    repeated = make_synthetic_market_data()

    pd.testing.assert_frame_equal(market_data.daily_levels, repeated.daily_levels)
    pd.testing.assert_frame_equal(market_data.benchmark_weights, repeated.benchmark_weights)
    assert market_data.daily_levels.index[0].year == 2029
    assert market_data.daily_levels.index[-1].year == 2035
    assert market_data.daily_levels.shape[1] == 12
    assert market_data.daily_levels.iloc[0].tolist() == pytest.approx([100] * 12)
    assert (market_data.benchmark_weights > 0).all().all()
    assert market_data.benchmark_weights.sum(axis=1).tolist() == pytest.approx(
        [1] * len(market_data.benchmark_weights)
    )


def test_synthetic_market_supports_both_strategies_and_attribution():
    market_data = make_synthetic_market_data()
    benchmark = market_data.daily_levels["S&P 500"]
    equal_weight = backtest_equal_weight(market_data)
    winners = backtest_prior_year_winners(market_data, top_n=3)
    start = winners.portfolio.growth.index[0]

    equal_comparison = compare_performance(equal_weight.growth, benchmark, start=start)
    winners_comparison = compare_performance(winners.portfolio.growth, benchmark, start=start)
    effects = sector_allocation(market_data, equal_weight, equal_comparison)

    pd.testing.assert_series_equal(
        equal_comparison.daily_cumulative_returns["S&P 500"],
        winners_comparison.daily_cumulative_returns["S&P 500"],
    )
    assert effects[BENCHMARK_RESIDUAL] == pytest.approx(0, abs=1e-10)
    assert effects.sum() == pytest.approx(equal_comparison.daily_cumulative_returns["Gap"].iloc[-1])
    assert not winners.selections.empty


def test_synthetic_reports_use_the_existing_results_layout():
    market_data = make_synthetic_market_data()
    benchmark = market_data.daily_levels["S&P 500"]
    equal_weight = backtest_equal_weight(market_data)
    comparison = compare_performance(equal_weight.growth, benchmark)
    effects = sector_allocation(market_data, equal_weight, comparison)
    winners = backtest_prior_year_winners(market_data, top_n=3)
    winners_comparison = compare_performance(winners.portfolio.growth, benchmark)

    for render, arguments, options in (
        (strategy_report, (market_data, equal_weight, comparison, effects), {}),
        (prior_year_winners_report, (winners_comparison,), {"top_n": 3}),
    ):
        default_report = render(*arguments, annual_risk_free_rate=0.0, **options)
        synthetic_report = render(*arguments, annual_risk_free_rate=0.0, synthetic=True, **options)

        assert "S&amp;P 500" in default_report
        assert "Simulated data" in synthetic_report
        assert "Synthetic benchmark" in synthetic_report
        assert "Bloomberg" not in synthetic_report
        assert "S&amp;P 500" not in synthetic_report
        for element in ("<details>", "<table", "<img"):
            assert default_report.count(element) == synthetic_report.count(element)
