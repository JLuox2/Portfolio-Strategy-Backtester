"""Load and validate Bloomberg history for the S&P 500 comparison."""

from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook


DEFAULT_DATA_DIRECTORY = Path(__file__).resolve().parents[1] / "data"

# Each sector has a Bloomberg total-return ticker and a label in the weight export.
SECTORS = {
    "Communication Services": ("SPTRTELS", "S&P 500 COMM SVC"),
    "Consumer Discretionary": ("SPTRCOND", "S&P 500 CONS DISCRET IDX"),
    "Consumer Staples": ("SPTRCONS", "S&P 500 CONS STAPLES IDX"),
    "Energy": ("SPTRENRS", "S&P 500 ENERGY INDEX"),
    "Financials": ("SPTRFINL", "S&P 500 FINANCIALS INDEX"),
    "Health Care": ("SPTRHLTH", "S&P 500 HEALTH CARE IDX"),
    "Industrials": ("SPTRINDU", "S&P 500 INDUSTRIALS IDX"),
    "Information Technology": ("SPTRINFT", "S&P 500 INFO TECH INDEX"),
    "Materials": ("SPTRMATR", "S&P 500 MATERIALS INDEX"),
    "Real Estate": ("SPTRRLST", "S&P 500 REAL ESTATE IDX"),
    "Utilities": ("SPTRUTIL", "S&P 500 UTILITIES INDEX"),
}
DAILY_SERIES = {
    "SPTR": "S&P 500",
    **{ticker: name for name, (ticker, _) in SECTORS.items()},
}


@dataclass(frozen=True)
class MarketData:
    """Daily USD index levels and month-end benchmark weights as fractions."""

    daily_levels: pd.DataFrame
    benchmark_weights: pd.DataFrame
    weight_source_dates: pd.Series


def load_market_data(data_directory: str | Path = DEFAULT_DATA_DIRECTORY) -> MarketData:
    """Read Bloomberg exports by sheet layout and ticker, independent of filenames."""
    root = Path(data_directory)
    if not root.is_dir():
        raise FileNotFoundError(f"Bloomberg data folder does not exist: {root}")

    daily_exports = defaultdict(list)
    weight_exports = []
    weight_labels = {label for _, label in SECTORS.values()}

    for path in sorted(root.glob("*.xlsx")):
        if path.name.startswith("~$"):
            continue
        with closing(load_workbook(path, read_only=True, data_only=True)) as workbook:
            for sheet in workbook.worksheets:
                rows = [row for row in sheet.values if any(value is not None for value in row)]
                if not rows:
                    continue

                source = f"{path.name} / {sheet.title}"
                layout = str(rows[0][0]).strip().upper()
                if layout == "SECURITY" and len(rows[0]) > 1:
                    ticker = str(rows[0][1]).strip().upper().removesuffix(" INDEX")
                    if ticker in DAILY_SERIES:
                        daily_exports[ticker].append(_read_daily_levels(rows, source))
                elif layout == "NAME" and any(
                    str(row[0]).strip().upper() in weight_labels for row in rows[1:]
                ):
                    weight_exports.append(_read_weights(rows, source))

    missing_tickers = sorted(DAILY_SERIES.keys() - daily_exports.keys())
    if missing_tickers:
        raise ValueError(
            f"Missing daily total-return exports in {root}: {', '.join(missing_tickers)}"
        )
    if not weight_exports:
        raise ValueError(f"No Bloomberg S&P 500 sector weight exports found in {root}")

    levels_by_ticker = {
        ticker: pd.concat(daily_exports[ticker]).sort_index() for ticker in DAILY_SERIES
    }
    trading_dates = levels_by_ticker["SPTR"].index
    for ticker, levels in levels_by_ticker.items():
        if not levels.index.is_unique:
            duplicate = levels.index[levels.index.duplicated()][0]
            raise ValueError(f"{ticker} has a duplicate daily observation on {duplicate.date()}")
        missing = trading_dates.difference(levels.index)
        extra = levels.index.difference(trading_dates)
        if len(missing) or len(extra):
            raise ValueError(
                f"{ticker} does not match the SPTR trading dates "
                f"({len(missing)} missing and {len(extra)} extra)"
            )

    daily_levels = pd.DataFrame(
        {DAILY_SERIES[ticker]: values for ticker, values in levels_by_ticker.items()}
    )
    weights = pd.concat(weight_exports).sort_index()
    return _align_month_ends(daily_levels, weights)


def _read_daily_levels(rows: list[tuple], source: str) -> pd.Series:
    for header_index, row in enumerate(rows):
        if str(row[0]).strip().upper() == "DATE":
            break
    else:
        raise ValueError(f"{source}: missing the daily Date header")

    headers = [str(value).strip().upper() for value in rows[header_index]]
    if headers.count("PX_LAST") != 1:
        raise ValueError(f"{source}: expected one PX_LAST column")
    metadata = {
        str(row[0]).strip().upper(): str(row[1]).strip().upper()
        for row in rows[:header_index]
        if len(row) > 1
    }
    if metadata.get("PERIOD") != "D" or metadata.get("CURRENCY") != "USD":
        raise ValueError(f"{source}: expected a daily USD export")

    observations = rows[header_index + 1 :]
    if not observations:
        raise ValueError(f"{source}: no daily observations")

    dates = _read_dates([row[0] for row in observations], source)
    price_column = headers.index("PX_LAST")
    levels = pd.to_numeric(
        pd.Series([row[price_column] for row in observations], index=dates),
        errors="coerce",
    )
    invalid = ~np.isfinite(levels) | (levels <= 0)
    if invalid.any():
        invalid_date = levels.index[invalid][0]
        raise ValueError(f"{source}: missing or invalid PX_LAST on {invalid_date.date()}")
    return levels


def _read_weights(rows: list[tuple], source: str) -> pd.DataFrame:
    labels = {label: sector for sector, (_, label) in SECTORS.items()}
    columns = {}
    for row in rows[1:]:
        sector = labels.get(str(row[0]).strip().upper())
        if sector is None:
            continue
        if sector in columns:
            raise ValueError(f"{source}: duplicate weight row for {sector}")
        columns[sector] = row[1:]

    missing = sorted(SECTORS.keys() - columns.keys())
    if missing:
        raise ValueError(f"{source}: missing sector weights for {', '.join(missing)}")

    dates = _read_dates(rows[0][1:], source)
    weights = pd.DataFrame(columns, index=dates, columns=list(SECTORS))
    weights = weights.apply(pd.to_numeric, errors="coerce")
    invalid = (~np.isfinite(weights) | (weights < 0) | (weights > 100)).any(axis=1)
    if invalid.any():
        invalid_date = weights.index[invalid][0]
        raise ValueError(f"{source}: missing or invalid sector weight on {invalid_date.date()}")

    # Allow minor Bloomberg rounding while preserving the supplied weights.
    off_total = (weights.sum(axis=1) - 100).abs() > 0.05
    if off_total.any():
        invalid_date = weights.index[off_total][0]
        raise ValueError(f"{source}: sector weights do not add to 100% on {invalid_date.date()}")
    return weights / 100


def _read_dates(values: list | tuple, source: str) -> pd.DatetimeIndex:
    if not values or any(not isinstance(value, (date, str)) for value in values):
        raise ValueError(f"{source}: expected populated Excel dates or date text")
    try:
        dates = pd.DatetimeIndex(pd.to_datetime(values, format="mixed"), name="date").normalize()
    except (TypeError, ValueError) as error:
        raise ValueError(f"{source}: could not parse the Bloomberg dates") from error
    if dates.hasnans:
        raise ValueError(f"{source}: missing dates")
    return dates


def _align_month_ends(daily_levels: pd.DataFrame, weights: pd.DataFrame) -> MarketData:
    trading_dates = daily_levels.index
    month_ends = trading_dates.to_series().groupby(trading_dates.to_period("M")).last()
    expected_months = pd.period_range(trading_dates[0], trading_dates[-1], freq="M")
    if not month_ends.index.equals(expected_months):
        raise ValueError("The daily total-return exports are missing a full trading month")

    source_dates = weights.index
    weight_months = source_dates.to_period("M")
    if not weight_months.is_unique:
        duplicate = weight_months[weight_months.duplicated()][0]
        raise ValueError(f"More than one benchmark weight snapshot for {duplicate}")
    if not weight_months.equals(expected_months):
        missing = ", ".join(map(str, expected_months.difference(weight_months))) or "none"
        extra = ", ".join(map(str, weight_months.difference(expected_months))) or "none"
        raise ValueError(
            f"Benchmark weight coverage differs from the daily series "
            f"(missing: {missing}; extra: {extra})"
        )

    aligned_dates = pd.DatetimeIndex(month_ends.array, name="date")
    before_close = source_dates < aligned_dates
    if before_close.any():
        invalid_date = source_dates[before_close][0]
        raise ValueError(
            f"Weight snapshot {invalid_date.date()} precedes its month's final trading close"
        )

    return MarketData(
        daily_levels=daily_levels,
        benchmark_weights=weights.set_axis(aligned_dates),
        weight_source_dates=pd.Series(source_dates, index=aligned_dates, name="Bloomberg date"),
    )
