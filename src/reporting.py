"""Render the selected backtest as a single notebook output."""

from base64 import b64encode
from html import escape
from io import BytesIO

import pandas as pd
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter

from .attribution import BENCHMARK_RESIDUAL
from .market_data import MarketData
from .performance import PerformanceComparison
from .portfolio import PortfolioBacktest


REPORT_STYLE = """
<style>
.portfolio-report { max-width: 1060px; line-height: 1.45; }
.portfolio-report h2, .portfolio-report h3, .portfolio-report p { margin: 0 0 .45rem; }
.portfolio-report h3 { font-size: 1em; }
.portfolio-report .report-meta { opacity: .8; }
.portfolio-report .report-overview { display: flex; flex-wrap: wrap; align-items: center; gap: .7rem 1.25rem; }
.portfolio-report .report-scorecard { flex: 1 1 265px; min-width: 0; }
.portfolio-report .report-chart { flex: 2 1 390px; min-width: 0; margin: 0; }
.portfolio-report img { display: block; width: 100%; height: auto; }
.portfolio-report table { width: 100%; margin: 0 0 .6rem; border-collapse: collapse; font-variant-numeric: tabular-nums; }
.portfolio-report th, .portfolio-report td { padding: .25rem .4rem; text-align: right; }
.portfolio-report tbody th, .portfolio-report thead th:first-child { text-align: left; }
.portfolio-report .report-scorecard td { white-space: nowrap; }
.portfolio-report .report-scorecard tbody tr + tr, .portfolio-report details { border-top: 1px solid rgba(128, 128, 128, .35); }
.portfolio-report summary { cursor: pointer; padding: .35rem 0; font-weight: 600; }
.portfolio-report details > div { padding: .2rem 0 .5rem; }
.portfolio-report .report-table-wrap { overflow-x: auto; }
</style>
"""


def strategy_report(
    market_data: MarketData,
    portfolio: PortfolioBacktest,
    comparison: PerformanceComparison,
    effects: pd.Series,
    *,
    annual_risk_free_rate: float,
    sector_date: str | None = None,
    synthetic: bool = False,
) -> str:
    """Render the backtest, comparison, and attribution already calculated in the notebook."""
    benchmark_name = "Synthetic benchmark" if synthetic else "S&P 500"
    daily = comparison.daily_cumulative_returns
    sectors = effects.drop(BENCHMARK_RESIDUAL).sort_values(ascending=False)
    selected_day = daily.index[-1] if sector_date is None else pd.Timestamp(sector_date)
    details = (
        _allocation_details(sectors, effects[BENCHMARK_RESIDUAL], daily["Gap"].iloc[-1], benchmark_name, synthetic),
        _comparison_details(comparison, "Equal-weight", benchmark_name),
        _return_history(comparison, benchmark_name),
        _daily_sector_detail(market_data, portfolio, selected_day, benchmark_name),
        _data_details(market_data, benchmark_name, synthetic),
    )
    return f"""
{REPORT_STYLE}
<article class="portfolio-report" aria-label="Equal-weight sector strategy report">
  {_overview(comparison, "Equal-weight", f"Equal-weight sectors vs. the {benchmark_name}", annual_risk_free_rate, benchmark_name, synthetic)}
  <p>{_sector_highlights(sectors)}</p>
  {"".join(details)}
</article>
"""


def prior_year_winners_report(
    comparison: PerformanceComparison,
    *,
    top_n: int,
    annual_risk_free_rate: float,
    rank_ic: pd.Series | None = None,
    synthetic: bool = False,
) -> str:
    """Render the prior-year winners' scorecard, signal summary, and return history."""
    strategy_name = f"Top {top_n} sectors" if top_n > 1 else "Top sector"
    benchmark_name = "Synthetic benchmark" if synthetic else "S&P 500"
    return f"""
{REPORT_STYLE}
<article class="portfolio-report" aria-label="Prior-year sector winners strategy report">
  {_overview(comparison, strategy_name, f"Prior-year sector winners vs. the {benchmark_name}", annual_risk_free_rate, benchmark_name, synthetic)}
  {_rank_ic_summary(rank_ic) if rank_ic is not None else ""}
  {_comparison_details(comparison, strategy_name, benchmark_name)}
  {_return_history(comparison, benchmark_name)}
</article>
"""


def _rank_ic_summary(rank_ic: pd.Series) -> str:
    completed = rank_ic.dropna()
    text = "Rank IC requires two consecutive completed calendar years with variation in sector returns."
    table = ""
    if not completed.empty:
        first, last = completed.index[[0, -1]]
        period = str(first) if first == last else f"{first}–{last}"
        text = (
            f"Mean Rank IC <strong>{completed.mean():+.2f}</strong> ({escape(period)}). "
            f"Positive in {completed.gt(0).sum()} of {len(completed)} annual observations."
        )
        annual_values = rank_ic.map("{:+.2f}".format, na_action="ignore")
        table = _table(annual_values.rename_axis("Holding year").to_frame("Rank IC"))
    return f"<section><h3>Rank IC</h3><p>{text}</p>{table}</section>"


def _overview(
    comparison: PerformanceComparison, strategy_name: str, title: str, annual_risk_free_rate: float,
    benchmark_name: str, synthetic: bool,
) -> str:
    daily = comparison.daily_cumulative_returns
    first, last = daily.index[[0, -1]]
    cumulative = daily.iloc[-1]
    metrics = comparison.risk_metrics
    scorecard = pd.DataFrame(
        {
            "Cumulative return": cumulative[metrics.index].map("{:.2%}".format),
            "CAGR": metrics["Annualized return"].map("{:.2%}".format, na_action="ignore"),
            "Sharpe ratio": metrics["Sharpe ratio"].map("{:.2f}".format, na_action="ignore"),
            "Max drawdown": metrics["Max drawdown"].map("{:.2%}".format),
        }
    ).T.rename(columns={"Portfolio": strategy_name, "S&P 500": benchmark_name})
    provenance = "Simulated data · " if synthetic else ""
    return f"""
  <header>
    <h2>{escape(title)}</h2>
    <p class="report-meta">{provenance}{first:%b %d, %Y} to {last:%b %d, %Y} · USD total returns · Cash rate {annual_risk_free_rate:.2%} · Before trading costs</p>
    <p><strong>{_takeaway(cumulative["Gap"], metrics["Max drawdown"], strategy_name, benchmark_name)}</strong></p>
  </header>
  <div class="report-overview">
    <div class="report-scorecard">{_table(scorecard)}</div>
    <figure class="report-chart">{_chart(comparison.monthly_cumulative_returns, strategy_name, benchmark_name)}</figure>
  </div>
"""


def _chart(monthly: pd.DataFrame, strategy_name: str, benchmark_name: str) -> str:
    figure = Figure(figsize=(7.1, 3.05), layout="constrained", facecolor="white")
    returns, gap = figure.subplots(2, 1, sharex=True, height_ratios=[2, 1])
    returns.plot(monthly.index, monthly["Portfolio"], label=strategy_name, color="#087F75")
    returns.plot(monthly.index, monthly["S&P 500"], label=benchmark_name, color="#354A67", linestyle="--")
    returns.set_ylabel("Cumulative return")
    returns.yaxis.set_major_formatter(PercentFormatter(1))
    returns.legend(frameon=False, fontsize=9)
    gap.axhline(0, color="#8793A1", linewidth=0.8)
    gap.plot(monthly.index, monthly["Gap"], color="#087F75")
    gap.set_ylabel("Gap (pp)")
    gap.yaxis.set_major_formatter(PercentFormatter(1, symbol=""))
    locator = AutoDateLocator(minticks=3, maxticks=7)
    gap.xaxis.set_major_locator(locator)
    gap.xaxis.set_major_formatter(ConciseDateFormatter(locator))
    for axis in (returns, gap):
        axis.yaxis.set_major_locator(MaxNLocator(nbins=4))
        axis.tick_params(labelsize=9)
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", alpha=0.2)
    output = BytesIO()
    figure.savefig(output, format="png", dpi=150)
    encoded = b64encode(output.getvalue()).decode("ascii")
    return f'<img src="data:image/png;base64,{encoded}" alt="Cumulative total returns for both series above the portfolio-minus-benchmark gap">'


def _takeaway(return_gap: float, drawdowns: pd.Series, strategy_name: str, benchmark_name: str) -> str:
    gap = round(100 * return_gap, 2)
    depth = round(100 * (drawdowns["S&P 500"] - drawdowns["Portfolio"]), 2)
    result = f"matched the {escape(benchmark_name)}'s cumulative return"
    if gap:
        direction = "beat" if gap > 0 else "trailed"
        result = f"{direction} the {escape(benchmark_name)} by {abs(gap):.2f} pp"
    drawdown = "had the same max drawdown"
    if depth:
        direction = "deeper" if depth > 0 else "shallower"
        drawdown = f"had a {abs(depth):.2f} pp {direction} max drawdown"
    return f"{escape(strategy_name)} {result} and {drawdown}."


def _sector_highlights(sectors: pd.Series) -> str:
    highlights = []
    if sectors.iloc[0] >= 0.00005:
        highlights.append(f"Helped most · {escape(sectors.index[0])} {_pp(sectors.iloc[0])}")
    if sectors.iloc[-1] <= -0.00005:
        highlights.append(f"Hurt most · {escape(sectors.index[-1])} {_pp(sectors.iloc[-1])}")
    return " &nbsp;|&nbsp; ".join(highlights) or "Sector allocation effects round to zero."


def _allocation_details(
    sectors: pd.Series, residual: float, total_gap: float, benchmark_name: str, synthetic: bool,
) -> str:
    totals = pd.Series(
        {"Total sector allocation": sectors.sum(), BENCHMARK_RESIDUAL: residual, "Cumulative return gap": total_gap}
    )
    values = pd.concat([sectors, totals]).map(_pp).rename("Effect").to_frame()
    values.index.name = "Sector or reconciliation"
    benchmark_source = "" if synthetic else "published "
    return _details(
        f"Sector attribution vs. the {benchmark_name}",
        "<p>Brinson–Fachler sector allocation effects are linked across the selected dates. "
        f"The residual reconciles the sectors to the {benchmark_source}{escape(benchmark_name)} return.</p>" + _table(values),
    )


def _comparison_details(comparison: PerformanceComparison, strategy_name: str, benchmark_name: str) -> str:
    metrics = comparison.risk_metrics
    drawdowns = metrics[["Drawdown peak", "Drawdown trough"]].apply(lambda dates: dates.dt.strftime("%Y-%m-%d"))
    drawdowns["Max drawdown"] = metrics["Max drawdown"].map("{:.2%}".format)
    extremes = comparison.gap_extremes.copy()
    extremes["Trading close"] = extremes["Trading close"].dt.strftime("%Y-%m-%d")
    extremes["Gap"] = extremes["Gap"].where(extremes["Trading close"].notna()).map(_pp, na_action="ignore")
    counts = comparison.outperformance_counts.copy()
    counts["Ahead share"] = counts["Ahead"].div(counts["Total"].where(counts["Total"] > 0)).map(
        "{:.1%}".format, na_action="ignore"
    )
    return _details(
        "Drawdowns and benchmark comparisons",
        "<h3>Worst drawdowns</h3>" + _table(drawdowns.rename(index={"Portfolio": strategy_name, "S&P 500": benchmark_name}))
        + "<h3>Largest cumulative lead and lag</h3>" + _table(extremes)
        + "<h3>Outperformance counts</h3>" + _table(counts),
    )


def _return_history(comparison: PerformanceComparison, benchmark_name: str) -> str:
    yearly = comparison.calendar_year_returns.copy()
    yearly["Start close"] = yearly["Start close"].dt.strftime("%Y-%m-%d")
    yearly["End close"] = yearly["End close"].dt.strftime("%Y-%m-%d")
    yearly["Full year"] = yearly["Full year"].map({True: "Full year", False: "Partial year"})
    yearly = yearly[["Start close", "End close", "Full year", "Portfolio", "S&P 500", "Gap"]]
    monthly = comparison.monthly_returns.tail(12).copy()
    monthly.index = monthly.index.strftime("%Y-%m-%d").rename("Trading close")
    for table in (yearly, monthly):
        table["Portfolio"] = table["Portfolio"].map("{:.2%}".format)
        table["S&P 500"] = table["S&P 500"].map("{:.2%}".format)
        table["Gap"] = table["Gap"].map(_pp)
    yearly = yearly.rename(columns={"Full year": "Coverage", "S&P 500": benchmark_name})
    monthly = monthly.rename(columns={"S&P 500": benchmark_name})
    return _details(
        "Calendar-year and recent monthly returns",
        "<h3>Calendar-year returns</h3>" + _table(yearly)
        + "<h3>Latest 12 monthly periods</h3>" + _table(monthly),
    )


def _daily_sector_detail(
    market_data: MarketData, portfolio: PortfolioBacktest, date: pd.Timestamp, benchmark_name: str,
) -> str:
    if date not in portfolio.daily_returns.index:
        raise ValueError("Choose a sector detail date that is a trading close after the initial backtest close.")
    benchmark = market_data.daily_levels["S&P 500"].pct_change(fill_method=None).loc[date]
    portfolio_return = portfolio.daily_returns.loc[date]
    table = pd.DataFrame(
        {
            "Opening weight": portfolio.opening_weights.loc[date].map("{:.2%}".format),
            "Sector return": portfolio.sector_returns.loc[date].map("{:+.2%}".format),
            "Portfolio contribution": portfolio.sector_contributions.loc[date].map(_pp),
        }
    ).loc[portfolio.sector_contributions.loc[date].sort_values(ascending=False).index]
    return _details(
        f"Daily sector contributions · {date:%b %d, %Y}",
        f"<p>Equal-weight {portfolio_return:+.2%} · {escape(benchmark_name)} {benchmark:+.2%} "
        f"· Gap {_pp(portfolio_return - benchmark)}</p>" + _table(table),
    )


def _data_details(market_data: MarketData, benchmark_name: str, synthetic: bool) -> str:
    coverage = pd.DataFrame(
        [
            (len(values), values.shape[1], values.index[0].date(), values.index[-1].date())
            for values in (market_data.daily_levels, market_data.benchmark_weights)
        ],
        index=["Daily total-return levels", f"Monthly {benchmark_name} sector weights"],
        columns=["Observations", "Series", "First close", "Last close"],
    )
    weight_dates = market_data.weight_source_dates
    if synthetic:
        weight_dates = weight_dates.rename("Synthetic date")
    adjusted = weight_dates[weight_dates.ne(weight_dates.index)].rename_axis("Trading close").reset_index()
    adjustments = "<p>All weight snapshots match trading month-end dates.</p>"
    if not adjusted.empty:
        adjustments = "<h3>Weight snapshots aligned to the trading month-end</h3>" + _table(adjusted, index=False)
    source = "Simulated" if synthetic else "Bloomberg"
    levels = market_data.daily_levels.head(3).round(2).rename(columns={"S&P 500": benchmark_name})
    return _details(
        "Data coverage and methodology",
        f"<p>{source} total-return levels and sector weights in USD. The strategy resets to equal sector weights "
        "at each month-end close. CAGR uses windows of at least one year. Sharpe uses daily excess returns "
        "and 252 trading days per year. Drawdowns use daily closes.</p>" + _table(coverage) + adjustments
        + "<h3>First three daily index observations</h3>" + _table(levels)
        + "<h3>First three sector weight snapshots (%)</h3>"
        + _table(market_data.benchmark_weights.head(3).mul(100).round(2)),
    )


def _pp(value: float) -> str:
    scaled = round(100 * value, 2)
    return f"{scaled:+.2f} pp" if scaled else "0.00 pp"


def _details(label: str, body: str) -> str:
    return f"<details><summary>{escape(label)}</summary><div>{body}</div></details>"


def _table(values: pd.DataFrame, *, index: bool = True) -> str:
    html = values.to_html(index=index, border=0, na_rep="—", justify="right")
    return f'<div class="report-table-wrap">{html}</div>'
