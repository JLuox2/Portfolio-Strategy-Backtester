"""Compare portfolio and benchmark returns over the same trading closes."""

from dataclasses import dataclass
from math import expm1, isfinite, log1p, sqrt

import pandas as pd


TRADING_DAYS_PER_YEAR = 252


@dataclass(frozen=True)
class PerformanceComparison:
    """Period returns, gaps, and risk metrics for a shared comparison window."""

    daily_cumulative_returns: pd.DataFrame
    monthly_cumulative_returns: pd.DataFrame
    monthly_returns: pd.DataFrame
    gap_extremes: pd.DataFrame
    outperformance_counts: pd.DataFrame
    calendar_year_returns: pd.DataFrame
    risk_metrics: pd.DataFrame


def compare_performance(
    portfolio_growth: pd.Series,
    benchmark_levels: pd.Series,
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
    *,
    annual_risk_free_rate: float = 0.0,
) -> PerformanceComparison:
    """Rebase at the first selected close and use a constant annual cash rate in fractions."""
    if not isfinite(annual_risk_free_rate) or annual_risk_free_rate <= -1:
        raise ValueError("The annual risk-free rate must be finite and greater than -100%.")

    month_ends = portfolio_growth.groupby(portfolio_growth.index.to_period("M")).tail(1).index
    portfolio_growth = portfolio_growth.loc[start:end]
    if len(portfolio_growth) < 2:
        raise ValueError("Select a comparison period with at least two trading closes.")

    benchmark_levels = benchmark_levels.reindex(portfolio_growth.index)
    if benchmark_levels.isna().any():
        raise ValueError("The benchmark must cover every trading close in the comparison.")

    levels = pd.DataFrame({"Portfolio": portfolio_growth, "S&P 500": benchmark_levels})
    daily_cumulative_returns = levels.div(levels.iloc[0]).sub(1)
    gap = daily_cumulative_returns["Portfolio"] - daily_cumulative_returns["S&P 500"]
    daily_cumulative_returns["Gap"] = gap

    report_dates = month_ends.intersection(levels.index).union(levels.index[[0, -1]])
    monthly_returns = _period_returns(levels.loc[report_dates])

    # A full month runs from the previous month-end close to the current one.
    is_month_end = report_dates.isin(month_ends)
    full_months = is_month_end[:-1] & is_month_end[1:]
    outperformance_counts = pd.DataFrame(
        [_count_gaps(gap.iloc[1:]), _count_gaps(monthly_returns.loc[full_months, "Gap"])],
        index=["Trading closes (cumulative)", "Full months (individual returns)"],
        columns=["Ahead", "Behind", "Tied"],
    )
    outperformance_counts["Total"] = outperformance_counts.sum(axis=1)

    largest_lead = gap.max()
    largest_lag = gap.min()
    gap_extremes = pd.DataFrame(
        {
            "Trading close": [
                gap.idxmax() if largest_lead > 0 else pd.NaT,
                gap.idxmin() if largest_lag < 0 else pd.NaT,
            ],
            "Gap": [largest_lead, largest_lag],
        },
        index=["Largest lead", "Largest lag"],
    )

    return PerformanceComparison(
        daily_cumulative_returns=daily_cumulative_returns,
        monthly_cumulative_returns=daily_cumulative_returns.loc[report_dates],
        monthly_returns=monthly_returns,
        gap_extremes=gap_extremes,
        outperformance_counts=outperformance_counts,
        calendar_year_returns=_calendar_year_returns(levels, month_ends[month_ends.month == 12]),
        risk_metrics=_risk_metrics(levels, annual_risk_free_rate),
    )


def _risk_metrics(levels: pd.DataFrame, annual_risk_free_rate: float) -> pd.DataFrame:
    first_close, last_close = levels.index[[0, -1]]
    annualized_return = pd.Series(float("nan"), index=levels.columns)
    if last_close >= first_close + pd.DateOffset(years=1):
        elapsed_years = (last_close.date() - first_close.date()).days / 365.25
        annualized_return = levels.iloc[-1].div(levels.iloc[0]).pow(1 / elapsed_years).sub(1)

    cash_return = expm1(log1p(annual_risk_free_rate) / TRADING_DAYS_PER_YEAR)
    excess_returns = levels.pct_change(fill_method=None).iloc[1:].sub(cash_return)
    volatility = excess_returns.std(ddof=1)
    # Treat floating-point noise in constant daily returns as zero volatility.
    sharpe_ratio = excess_returns.mean().div(volatility.where(volatility > 1e-12))
    sharpe_ratio *= sqrt(TRADING_DAYS_PER_YEAR)

    drawdowns = levels.div(levels.cummax()).sub(1)
    metrics = pd.DataFrame(
        {
            "Annualized return": annualized_return,
            "Sharpe ratio": sharpe_ratio,
            "Max drawdown": drawdowns.min(),
            "Drawdown peak": pd.Series(pd.NaT, index=levels.columns, dtype=levels.index.dtype),
            "Drawdown trough": pd.Series(pd.NaT, index=levels.columns, dtype=levels.index.dtype),
        }
    )
    for series, depth in metrics["Max drawdown"].items():
        if depth < 0:
            trough = drawdowns[series].idxmin()
            prior_levels = levels.loc[:trough, series]
            peak = prior_levels.index[prior_levels.eq(prior_levels.max())][-1]
            metrics.loc[series, ["Drawdown peak", "Drawdown trough"]] = [peak, trough]
    return metrics


def _period_returns(levels: pd.DataFrame) -> pd.DataFrame:
    returns = levels.pct_change(fill_method=None).iloc[1:]
    returns["Gap"] = returns["Portfolio"] - returns["S&P 500"]
    return returns


def _calendar_year_returns(levels: pd.DataFrame, year_ends: pd.DatetimeIndex) -> pd.DataFrame:
    calendar_closes = year_ends.intersection(levels.index).union(levels.index[[0, -1]])
    start_closes = calendar_closes[:-1]
    end_closes = calendar_closes[1:]
    full_years = (
        start_closes.isin(year_ends)
        & end_closes.isin(year_ends)
        & (end_closes.year == start_closes.year + 1)
    )

    yearly_returns = _period_returns(levels.loc[calendar_closes])
    yearly_returns.index = end_closes.year.rename("Year")
    yearly_returns["Start close"] = start_closes
    yearly_returns["End close"] = end_closes
    yearly_returns["Full year"] = full_years
    return yearly_returns


def _count_gaps(gaps: pd.Series) -> tuple[int, int, int]:
    # Treat differences from floating-point rounding as ties.
    gaps = gaps.round(12)
    return int(gaps.gt(0).sum()), int(gaps.lt(0).sum()), int(gaps.eq(0).sum())
