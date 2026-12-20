
"""Stock data retrieval using yfinance with CSV caching."""

from pathlib import Path
import re

import pandas as pd
import yfinance as yf


DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

VALID_PERIODS = {
    "1d", "5d", "1mo", "3mo", "6mo",
    "1y", "2y", "5y", "10y", "ytd", "max"
}

VALID_INTERVALS = {
    "1m", "2m", "5m", "15m", "30m",
    "60m", "90m", "1h", "1d", "5d",
    "1wk", "1mo", "3mo"
}


def validate_ticker(ticker: str) -> str:
    """Validate and normalize stock ticker."""

    ticker = ticker.strip().upper()

    if not ticker or not re.fullmatch(r"[A-Z0-9.^=-]+", ticker):
        raise ValueError("Invalid ticker symbol")

    return ticker


def get_history(
    ticker: str,
    period: str = "1y",
    interval: str = "1d",
    use_cache: bool = True
) -> pd.DataFrame:

    ticker = validate_ticker(ticker)

    if period not in VALID_PERIODS:
        raise ValueError(f"Invalid period: {period}")

    if interval not in VALID_INTERVALS:
        raise ValueError(f"Invalid interval: {interval}")

    cache_file = DATA_DIR / f"{ticker}_{period}_{interval}.csv"

    # Check cache
    if use_cache and cache_file.exists():

        age_hours = (
            pd.Timestamp.now().timestamp()
            - cache_file.stat().st_mtime
        ) / 3600

        if 0 <= age_hours < 6:
            try:
                return pd.read_csv(
                    cache_file,
                    index_col=0,
                    parse_dates=True
                )
            except (ValueError, OSError, pd.errors.ParserError):
                pass

    # Download stock data
    try:
        df = yf.Ticker(ticker).history(
            period=period,
            interval=interval,
            auto_adjust=True
        )
    except Exception as e:
        raise RuntimeError(f"Stock data download failed: {e}") from e

    if df.empty:
        raise ValueError(f"No stock data found for {ticker}")

    # Remove timezone information
    df.index = df.index.tz_localize(None)

    df = df[["Open", "High", "Low", "Close", "Volume"]]

    # Save cache
    df.to_csv(cache_file)

    return df


def get_company_info(ticker: str) -> dict:
    """Retrieve basic company fundamentals."""

    ticker = validate_ticker(ticker)

    try:
        info = yf.Ticker(ticker).info or {}
    except Exception as e:
        raise RuntimeError(
            f"Could not retrieve company information: {e}"
        ) from e

    keys = [
        "longName",
        "sector",
        "industry",
        "country",
        "currency",
        "marketCap",
        "trailingPE",
        "forwardPE",
        "dividendYield",
        "beta",
        "fiftyTwoWeekHigh",
        "fiftyTwoWeekLow",
        "longBusinessSummary"
    ]

    return {key: info.get(key) for key in keys}
