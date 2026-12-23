
"""Financial metric calculations. Pure functions on pandas objects (no network)."""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252


def daily_returns(close: pd.Series) -> pd.Series:
    return close.pct_change().dropna()


def sma(close: pd.Series, window: int) -> pd.Series:
    return close.rolling(window).mean()


def ema(close: pd.Series, window: int) -> pd.Series:
    return close.ewm(span=window, adjust=False).mean()


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / window, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / window, adjust=False).mean()

    rs = gain / loss.replace(0, np.nan)
    result = 100 - 100 / (1 + rs)

    result = result.mask((loss == 0) & (gain > 0), 100)
    result = result.mask((gain == 0) & (loss > 0), 0)
    result = result.mask((gain == 0) & (loss == 0), 50)

    return result


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=signal, adjust=False).mean()
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def bollinger(close: pd.Series, window: int = 20, k: float = 2.0) -> pd.DataFrame:
    mid = sma(close, window)
    sd = close.rolling(window).std()
    return pd.DataFrame({"mid": mid, "upper": mid + k * sd, "lower": mid - k * sd})


def max_drawdown(close: pd.Series) -> float:
    running_max = close.cummax()
    return float((close / running_max - 1).min())


def sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.0) -> float:
    excess = returns.dropna() - risk_free_rate / TRADING_DAYS

    if len(excess) < 2:
        return float("nan")

    sd = excess.std()

    if not np.isfinite(sd) or sd <= 0:
        return float("nan")

    return float(excess.mean() / sd * np.sqrt(TRADING_DAYS))


def trend_label(close: pd.Series) -> str:
    """Simple trend read: price vs SMA50/SMA200."""
    if close.empty:
        return "Not enough data for trend"

    last = close.iloc[-1]
    s50 = sma(close, 50).iloc[-1] if len(close) >= 50 else np.nan
    s200 = sma(close, 200).iloc[-1] if len(close) >= 200 else np.nan

    if not np.isnan(s50) and not np.isnan(s200):
        if last > s50 > s200:
            return "Uptrend (price > SMA50 > SMA200)"
        if last < s50 < s200:
            return "Downtrend (price < SMA50 < SMA200)"
        return "Mixed / sideways"

    if not np.isnan(s50):
        return "Above SMA50 (bullish)" if last > s50 else "Below SMA50 (bearish)"

    return "Not enough data for trend"


def summarize(df: pd.DataFrame, risk_free_rate: float = 0.0) -> dict:
    """Compute a headline metrics dict from an OHLCV DataFrame."""
    if df.empty or "Close" not in df.columns:
        raise ValueError("Stock data is empty or missing the Close column.")

    close = df["Close"].dropna()

    if len(close) < 2 or (close <= 0).any():
        raise ValueError("At least two valid positive closing prices are required.")

    rets = daily_returns(close)
    total_return = close.iloc[-1] / close.iloc[0] - 1

    years = max((len(close) - 1) / TRADING_DAYS, 1e-9)
    rsi_last = rsi(close).iloc[-1]

    return {
        "start_date": str(close.index[0].date()),
        "end_date": str(close.index[-1].date()),
        "last_close": round(float(close.iloc[-1]), 2),
        "period_high": round(float(close.max()), 2),
        "period_low": round(float(close.min()), 2),
        "total_return_pct": round(float(total_return) * 100, 2),
        "annualized_return_pct": round(float((1 + total_return) ** (1 / years) - 1) * 100, 2),
        "annualized_volatility_pct": round(float(rets.std() * np.sqrt(TRADING_DAYS)) * 100, 2),
        "sharpe_ratio": round(sharpe_ratio(rets, risk_free_rate), 2),
        "max_drawdown_pct": round(max_drawdown(close) * 100, 2),
        "rsi_14": None if np.isnan(rsi_last) else round(float(rsi_last), 2),
        "trend": trend_label(close),
    }


def compare(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Compare several tickers' headline metrics side by side."""
    rows = {t: summarize(df) for t, df in frames.items()}
    return pd.DataFrame(rows).T


def correlation(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rets = pd.DataFrame({t: daily_returns(df["Close"]) for t, df in frames.items()})
    return rets.corr().round(3)
