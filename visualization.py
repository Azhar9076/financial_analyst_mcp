"""Professional financial chart generation. Saves PNGs into reports/."""

from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd

import analyzer


REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

COLORS = {
    "price": "#2563EB",
    "sma20": "#F59E0B",
    "sma50": "#7C3AED",
    "band": "#93C5FD",
    "volume": "#64748B",
    "positive": "#16A34A",
    "negative": "#DC2626",
    "rsi": "#0F766E",
    "grid": "#DCE3EB",
    "text": "#172033",
}


def validate_stock_data(df: pd.DataFrame) -> pd.DataFrame:
    """Validate and return a sorted copy of historical stock data."""
    required = ["Close", "Volume"]

    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("Stock dataset is empty or invalid")

    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(missing)}")

    result = df.copy()
    for column in required:
        result[column] = pd.to_numeric(result[column], errors="coerce")

    result = result.replace([float("inf"), float("-inf")], pd.NA)
    result = result.dropna(subset=["Close", "Volume"])

    if result.empty:
        raise ValueError("No valid numeric Close and Volume values are available")
    if (result["Close"] <= 0).any():
        raise ValueError("Closing prices must be greater than zero")
    if (result["Volume"] < 0).any():
        raise ValueError("Trading volume cannot be negative")

    return result.sort_index()


def safe_filename(name: str) -> str:
    """Return a filesystem-safe filename component."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(name)).strip("_")
    return cleaned[:80] or "stock"


def _style_axis(ax):
    ax.set_facecolor("#FFFFFF")
    ax.grid(True, color=COLORS["grid"], linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=COLORS["text"], labelsize=8)
    for spine in ax.spines.values():
        spine.set_color(COLORS["grid"])


def _style_figure(fig, title: str):
    fig.patch.set_facecolor("#FFFFFF")
    fig.suptitle(title, fontsize=15, fontweight="bold",
                 color=COLORS["text"], y=0.985)


def _format_date_axis(ax):
    locator = mdates.AutoDateLocator(minticks=4, maxticks=8)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))


def price_chart(ticker: str, df: pd.DataFrame) -> str:
    """Create price, moving-average, Bollinger, volume and RSI charts."""
    df = validate_stock_data(df)
    close = df["Close"]
    volume = df["Volume"]

    bb = analyzer.bollinger(close)
    sma20 = analyzer.sma(close, 20)
    sma50 = analyzer.sma(close, 50)
    rsi = analyzer.rsi(close)

    fig, (ax_price, ax_volume, ax_rsi) = plt.subplots(
        3, 1, figsize=(12, 8.5), sharex=True,
        gridspec_kw={"height_ratios": [3.2, 1, 1.2]},
    )

    try:
        _style_figure(fig, f"{ticker} | Historical Price & Technical Indicators")
        ax_price.plot(close.index, close, color=COLORS["price"],
                      linewidth=1.8, label="Closing price")
        ax_price.plot(sma20.index, sma20, color=COLORS["sma20"],
                      linewidth=1.2, linestyle="--", label="SMA 20")
        ax_price.plot(sma50.index, sma50, color=COLORS["sma50"],
                      linewidth=1.2, linestyle="-.", label="SMA 50")

        if bb is not None and {"lower", "upper"}.issubset(bb.columns):
            ax_price.fill_between(
                bb.index,
                bb["lower"].to_numpy(dtype=float),
                bb["upper"].to_numpy(dtype=float),
                color=COLORS["band"], alpha=0.20, label="Bollinger Band",
            )

        ax_price.set_ylabel("Price", fontsize=9)
        ax_price.legend(loc="best", frameon=False, fontsize=8, ncol=2)
        _style_axis(ax_price)

        ax_volume.bar(volume.index, volume, width=1.0,
                      color=COLORS["volume"], alpha=0.75)
        ax_volume.set_ylabel("Volume", fontsize=9)
        ax_volume.yaxis.set_major_formatter(
            FuncFormatter(
                lambda value, _: (
                    f"{value / 1e6:.1f}M" if abs(value) >= 1e6
                    else f"{value / 1e3:.0f}K" if abs(value) >= 1e3
                    else f"{value:.0f}"
                )
            )
        )
        _style_axis(ax_volume)

        ax_rsi.plot(rsi.index, rsi, color=COLORS["rsi"],
                    linewidth=1.4, label="RSI 14")
        ax_rsi.axhspan(70, 100, color=COLORS["negative"], alpha=0.08)
        ax_rsi.axhspan(0, 30, color=COLORS["positive"], alpha=0.08)
        ax_rsi.axhline(70, color=COLORS["negative"],
                       linestyle="--", linewidth=0.9)
        ax_rsi.axhline(30, color=COLORS["positive"],
                       linestyle="--", linewidth=0.9)
        ax_rsi.axhline(50, color="#94A3B8", linestyle=":", linewidth=0.8)
        ax_rsi.set_ylim(0, 100)
        ax_rsi.set_ylabel("RSI", fontsize=9)
        ax_rsi.set_xlabel("Date", fontsize=9)
        ax_rsi.legend(loc="upper left", frameon=False, fontsize=8)
        _style_axis(ax_rsi)
        _format_date_axis(ax_rsi)

        fig.tight_layout(rect=(0, 0, 1, 0.96))
        path = REPORTS_DIR / f"{safe_filename(ticker)}_price.png"
        fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
        return str(path.resolve())
    finally:
        plt.close(fig)


def _validate_close_series(df: pd.DataFrame) -> pd.Series:
    """Validate and return a sorted positive closing-price series."""
    if df is None or not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("Stock dataset is empty or invalid")
    if "Close" not in df.columns:
        raise ValueError("Dataset is missing required column: Close")

    close = pd.to_numeric(df["Close"], errors="coerce")
    close = close.replace([float("inf"), float("-inf")], pd.NA).dropna()

    if close.empty:
        raise ValueError("No valid numeric Close values are available")
    if (close <= 0).any():
        raise ValueError("Closing prices must be greater than zero")

    return close.sort_index()


def comparison_chart(frames: dict[str, pd.DataFrame]) -> str:
    """Compare price performance from each series' starting value of 100."""
    if not frames:
        raise ValueError("No stock datasets provided")

    series_map: dict[str, pd.Series] = {}
    date_ranges: dict[str, tuple[str, str]] = {}

    for ticker, raw_df in frames.items():
        close = _validate_close_series(raw_df)
        series_map[str(ticker)] = close
        date_ranges[str(ticker)] = (
            str(close.index[0].date()),
            str(close.index[-1].date()),
        )

    if not series_map:
        raise ValueError("No valid stock prices to compare")

    unique_ranges = set(date_ranges.values())
    dates_aligned = len(unique_ranges) == 1

    fig, ax = plt.subplots(figsize=(12, 6))
    try:
        _style_figure(fig, "Relative Stock Performance | Base = 100")

        if dates_aligned:
            start_str, end_str = next(iter(unique_ranges))
            subtitle = f"Date range: {start_str} to {end_str}"
        else:
            subtitle = (
                "Note: Date ranges differ across tickers; "
                "each series starts at 100 on its first available date"
            )
        fig.text(
            0.5, 0.935, subtitle,
            ha="center", va="center",
            fontsize=9, color="#64748B",
        )

        for ticker, close in series_map.items():
            normalized = close.div(close.iloc[0]).mul(100)
            if dates_aligned:
                label = ticker
            else:
                start_str, end_str = date_ranges[ticker]
                label = f"{ticker} ({start_str} to {end_str})"
            ax.plot(normalized.index, normalized, linewidth=1.8, label=label)

        ax.axhline(100, color="#64748B", linestyle="--",
                   linewidth=0.9, alpha=0.8)
        ax.set_ylabel("Indexed price (starting value = 100)", fontsize=9)
        ax.set_xlabel("Date", fontsize=9)
        ax.legend(
            loc="best", frameon=False,
            fontsize=8 if dates_aligned else 7.5,
            ncol=2 if dates_aligned else 1,
        )
        _style_axis(ax)
        _format_date_axis(ax)

        fig.tight_layout(rect=(0, 0, 1, 0.91))
        ticker_part = "_".join(safe_filename(t)[:24] for t in series_map.keys())
        path = REPORTS_DIR / f"compare_{ticker_part[:120]}.png"
        fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
        return str(path.resolve())
    finally:
        plt.close(fig)


def returns_histogram(ticker: str, df: pd.DataFrame) -> str:
    """Plot the distribution of daily percentage returns."""
    df = validate_stock_data(df)
    returns = analyzer.daily_returns(df["Close"]).dropna().mul(100)
    if returns.empty:
        raise ValueError("Not enough data to calculate daily returns")

    fig, ax = plt.subplots(figsize=(10, 5.5))
    try:
        _style_figure(fig, f"{ticker} | Daily Return Distribution")
        ax.hist(returns, bins="auto", color=COLORS["price"],
                alpha=0.78, edgecolor="white", linewidth=0.5)

        mean_return = returns.mean()
        ax.axvline(mean_return, color=COLORS["negative"],
                   linestyle="--", linewidth=1.5,
                   label=f"Mean: {mean_return:.2f}%")
        ax.axvline(0, color="#334155", linestyle="-",
                   linewidth=1, alpha=0.8, label="Zero return")

        ax.set_xlabel("Daily return (%)", fontsize=9)
        ax.set_ylabel("Number of trading days", fontsize=9)
        ax.legend(frameon=False, fontsize=8)
        _style_axis(ax)

        fig.tight_layout(rect=(0, 0, 1, 0.94))
        path = REPORTS_DIR / f"{safe_filename(ticker)}_returns_hist.png"
        fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
        return str(path.resolve())
    finally:
        plt.close(fig)
