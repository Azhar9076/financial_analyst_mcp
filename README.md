# Financial Analyst MCP

An educational, AI-powered stock analysis project combining historical market data, Python financial calculations, a local Model Context Protocol (MCP) server, an `AsyncGroq` agent, Matplotlib charts, and ReportLab PDF reports.

## Architecture

```text
User → Groq LLM Agent (AsyncGroq) → MCP Client → MCP Server (STDIO) → Financial Tools → yfinance
```

Python performs all financial calculations. The LLM interprets and explains tool outputs rather than inventing prices or metrics.

## Project Structure

| File | Role |
|---|---|
| `server.py` | MCP server (STDIO, `MCPServer`) exposing financial tools |
| `stock_data.py` | `yfinance` data retrieval, validation, and 6-hour CSV caching in `data/` |
| `analyzer.py` | Pure Pandas/NumPy metrics: returns, SMA/EMA, RSI, MACD, Bollinger, Sharpe, drawdown, trend, comparison, correlation |
| `agent.py` | Interactive `AsyncGroq` agent connecting to `server.py` over STDIO and generating PDF reports |
| `prompts.py` | System prompt (`FINANCIAL_ANALYST_PROMPT`) enforcing grounding, clarity, and financial safety |
| `visualization.py` | Matplotlib PNG charts (price/indicators, relative comparison, return histogram) saved to `reports/` |
| `report.py` | ReportLab PDF generators for single-stock and multi-stock comparison reports saved to `reports/` |
| `data/` | Cached historical OHLCV CSV files |
| `reports/` | Generated PNG charts and PDF reports |

## Setup

1. Create and activate a virtual environment (Python 3.13+ recommended):

```bash
python -m venv venv
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# macOS/Linux:
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure environment variables:

```bash
# Copy .env.example to .env and add your real Groq API key
cp .env.example .env
```

Indian stocks use Yahoo suffixes: `RELIANCE.NS`, `TCS.NS`, `INFY.NS`.

- `GROQ_API_KEY` (required): Groq API key used by `AsyncGroq`
- `GROQ_MODEL` (optional): overrides the default model (`openai/gpt-oss-120b`)

- `get_stock_history(ticker, period, last_n)`
- `analyze_stock(ticker, period, risk_free_rate)`
- `compare_stocks(tickers, period)`
- `generate_chart(ticker, period)`
- `company_info(ticker)`
- `ask_analyst(question)`

## Usage

Run the interactive Financial Analyst agent:

```bash
python agent.py
```


