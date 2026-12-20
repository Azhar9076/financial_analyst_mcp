
"""Financial Analyst MCP server (stdio). Run: python server.py"""

from __future__ import annotations

# import mcp sever
from mcp.server.mcpserver import MCPServer


# import agent
import analyzer
import stock_data
import visualization

mcp = MCPServer("financial-analyst")


def clean_ticker(ticker: str) -> str:
    """Normalize and validate ticker input."""
    ticker = ticker.strip().upper()

    if not ticker:
        raise ValueError("Ticker cannot be empty.")

    return ticker


@mcp.tool()
def get_stock_history(
    ticker: str,
    period: str = "1y",
    last_n: int = 10
) -> dict:
    """Fetch historical OHLCV data."""

    ticker = clean_ticker(ticker)

    if not 1 <= last_n <= 100:
        raise ValueError("last_n must be between 1 and 100.")

    df = stock_data.get_history(ticker, period)

    tail = df.tail(last_n).round(2)
    tail.index = tail.index.strftime("%Y-%m-%d")

    return {
        "ticker": ticker,
        "rows": len(df),
        "recent": tail.to_dict(orient="index")
    }


@mcp.tool()
def analyze_stock(
    ticker: str,
    period: str = "1y",
    risk_free_rate: float = 0.0
) -> dict:
    """Calculate financial metrics for a stock."""

    ticker = clean_ticker(ticker)

    df = stock_data.get_history(ticker, period)

    return {
        "ticker": ticker,
        "period": period,
        **analyzer.summarize(df, risk_free_rate)
    }


@mcp.tool()
def compare_stocks(
    tickers: list[str],
    period: str = "1y"
) -> dict:
    """Compare multiple stocks and calculate correlation."""

    if not tickers:
        raise ValueError("Please provide at least one ticker.")

    tickers = list(dict.fromkeys(clean_ticker(t) for t in tickers))

    if len(tickers) < 2:
        raise ValueError("Provide at least two different tickers.")

    frames = {
        ticker: stock_data.get_history(ticker, period)
        for ticker in tickers
    }

    metrics = analyzer.compare(frames)
    correlation = analyzer.correlation(frames)

    return {
        "metrics": metrics.to_dict(orient="index"),
        "correlation": correlation.to_dict(),
        "chart_path": visualization.comparison_chart(frames)
    }


@mcp.tool()
def generate_chart(ticker: str, period: str = "1y") -> str:
    """Generate a stock price chart."""

    ticker = clean_ticker(ticker)

    df = stock_data.get_history(ticker, period)

    return visualization.price_chart(ticker, df)


@mcp.tool()
def company_info(ticker: str) -> dict:
    """Get basic company fundamentals."""

    ticker = clean_ticker(ticker)

    return {
        "ticker": ticker,
        "information": stock_data.get_company_info(ticker)
    }


# @mcp.tool()
# def ask_analyst(question: str) -> str:
#     """Answer natural-language financial analysis questions."""

#     if not question.strip():
#         raise ValueError("Question cannot be empty.")

#     return agent.ask(question.strip())


if __name__ == "__main__":
    mcp.run()
