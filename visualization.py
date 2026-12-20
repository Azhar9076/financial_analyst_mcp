
"""Financial chart generation. Saves PNGs into reports/."""

from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

import analyzer


REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def validate_stock_data(df):
    """Validate historical stock price data."""

    required_columns = ["Close", "Volume"]

    if df is None or df.empty:
        raise ValueError("Stock dataset is empty")

    if not all(col in df.columns for col in required_columns):
        raise ValueError("Dataset must contain Close and Volume columns")

    if not pd.api.types.is_numeric_dtype(df["Close"]):
        raise ValueError("Close column must contain numeric values")

    if not pd.api.types.is_numeric_dtype(df["Volume"]):
        raise ValueError("Volume column must contain numeric values")

    return df.sort_index()


def safe_filename(name):
    """Remove unsafe characters from filenames."""

    return re.sub(r"[^A-Za-z0-9_-]", "_", name)


def price_chart(ticker: str, df: pd.DataFrame) -> str:
    """Price chart with SMA, Bollinger Bands, Volume and RSI."""

    df = validate_stock_data(df)
    close = df["Close"]

    bb = analyzer.bollinger(close)

    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1,
        figsize=(11, 8),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1, 1]}
    )

    # Price and indicators
    ax1.plot(close, label="Close", linewidth=1.4)
    ax1.plot(analyzer.sma(close, 20), label="SMA 20")
    ax1.plot(analyzer.sma(close, 50), label="SMA 50")

    ax1.fill_between(
        bb.index,
        bb["lower"],
        bb["upper"],
        alpha=0.12,
        label="Bollinger Bands"
    )

    ax1.set_title(f"{ticker} - Price & Indicators")
    ax1.legend()
    ax1.grid(alpha=0.3)

    # Trading volume
    ax2.bar(df.index, df["Volume"], width=1.0)
    ax2.set_ylabel("Volume")
    ax2.grid(alpha=0.3)

    # RSI
    r = analyzer.rsi(close)

    ax3.plot(r, linewidth=1)
    ax3.axhline(70, linestyle="--")
    ax3.axhline(30, linestyle="--")
    ax3.set_ylim(0, 100)
    ax3.set_ylabel("RSI 14")
    ax3.grid(alpha=0.3)

    fig.tight_layout()

    filename = safe_filename(ticker) + "_price.png"
    path = REPORTS_DIR / filename

    fig.savefig(path, dpi=130)
    plt.close(fig)

    return str(path)


def comparison_chart(frames: dict[str, pd.DataFrame]) -> str:
    """Compare stock performance using base 100 normalization."""

    if not frames:
        raise ValueError("No stock datasets provided")

    fig, ax = plt.subplots(figsize=(11, 5.5))

    for ticker, df in frames.items():

        df = validate_stock_data(df)
        close = df["Close"].dropna()

        if close.empty or close.iloc[0] == 0:
            continue

        normalized = (close / close.iloc[0]) * 100

        ax.plot(normalized, label=ticker)

    if not ax.lines:
        plt.close(fig)
        raise ValueError("No valid stock prices to compare")

    ax.set_title("Normalized Performance (Base = 100)")
    ax.set_ylabel("Performance")
    ax.legend()
    ax.grid(alpha=0.3)

    fig.tight_layout()

    filename = "compare_" + "_".join(
        safe_filename(t) for t in frames.keys()
    ) + ".png"

    path = REPORTS_DIR / filename

    fig.savefig(path, dpi=130)
    plt.close(fig)

    return str(path)


def returns_histogram(ticker: str, df: pd.DataFrame) -> str:
    """Display distribution of daily stock returns."""

    df = validate_stock_data(df)

    returns = analyzer.daily_returns(df["Close"]).dropna() * 100

    if returns.empty:
        raise ValueError("Not enough data to calculate returns")

    fig, ax = plt.subplots(figsize=(8, 5))

    ax.hist(returns, bins=50)

    ax.set_title(f"{ticker} - Daily Return Distribution")
    ax.set_xlabel("Daily Return (%)")
    ax.set_ylabel("Frequency")
    ax.grid(alpha=0.3)

    fig.tight_layout()

    filename = safe_filename(ticker) + "_returns_hist.png"
    path = REPORTS_DIR / filename

    fig.savefig(path, dpi=130)
    plt.close(fig)

    return str(path)
