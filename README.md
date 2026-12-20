# Financial Analyst MCP

An AI-powered MCP server that fetches stock data, computes financial metrics, generates charts,
and answers natural-language questions about stocks.

## Structure

| File | Role |
|------|------|
| `server.py` | MCP server (FastMCP, stdio) exposing the tools |
| `stock_data.py` | yfinance data fetching + CSV caching in `data/` |
| `analyzer.py` | Returns, SMA/EMA, RSI, MACD, Bollinger, Sharpe, drawdown, trend |
| `visualization.py` | Matplotlib charts saved to `reports/` |
| `agent.py` | Natural-language agent (Claude tool-use, or rule-based fallback) |

## Setup

```bash
pip install -r requirements.txt
cp .env .env.local   # optional; add ANTHROPIC_API_KEY in .env for LLM mode
```

## Run

```bash
python server.py                                   # start MCP server (stdio)
python agent.py "Compare AAPL and MSFT over 2 years"   # try the agent directly
```

Indian stocks use Yahoo suffixes: `RELIANCE.NS`, `TCS.NS`, `INFY.NS`.

## MCP tools

- `get_stock_history(ticker, period, last_n)`
- `analyze_stock(ticker, period, risk_free_rate)`
- `compare_stocks(tickers, period)`
- `generate_chart(ticker, period)`
- `company_info(ticker)`
- `ask_analyst(question)`

## Connect to Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "financial-analyst": {
      "command": "python",
      "args": ["/absolute/path/to/financial-analyst-mcp/server.py"]
    }
  }
}
```

## Disclaimer

Educational use only. Not investment advice.
