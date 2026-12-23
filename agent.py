
import os
import sys
import json
import math
import asyncio
import logging
from pathlib import Path

from dotenv import load_dotenv
from groq import AsyncGroq

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from prompts import FINANCIAL_ANALYST_PROMPT
from report import generate_pdf_report, generate_comparison_pdf_report


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found. Check your .env file.")

groq_client = AsyncGroq(api_key=api_key)

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
MAX_TOOL_ROUNDS = 5

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s: %(message)s"
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# MCP Server Configuration
# --------------------------------------------------

server_params = StdioServerParameters(
    command=sys.executable,
    args=[str(BASE_DIR / "server.py")],
    env=None
)


# --------------------------------------------------
# MCP Tool Conversion
# --------------------------------------------------

def convert_mcp_tools(mcp_tools):
    """Convert MCP tool definitions into Groq function definitions."""

    groq_tools = []

    for tool in mcp_tools:
        groq_tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema
            }
        })

    return groq_tools


# --------------------------------------------------
# MCP Result Handling
# --------------------------------------------------

def _sanitize_json_value(value):
    """Replace non-finite floats (NaN/Infinity) with None for strict JSON."""

    if isinstance(value, float) and not math.isfinite(value):
        return None

    if isinstance(value, dict):
        return {k: _sanitize_json_value(v) for k, v in value.items()}

    if isinstance(value, list):
        return [_sanitize_json_value(item) for item in value]

    return value


def extract_tool_result(result):
    """Convert MCP results into text for Groq."""

    if result.is_error:
        error_messages = [
            item.text
            for item in result.content
            if hasattr(item, "text")
        ]

        return json.dumps({
            "error": True,
            "message": "\n".join(error_messages)
            or "MCP tool execution failed."
        })

    if result.structured_content is not None:
        return json.dumps(
            _sanitize_json_value(result.structured_content),
            default=str,
            allow_nan=False
        )

    content = [
        item.text
        for item in result.content
        if hasattr(item, "text")
    ]

    return "\n".join(content)


def get_tool_value(result):
    """Extract structured data or text from an MCP tool result."""

    if result.is_error:
        return None

    data = result.structured_content

    if isinstance(data, dict):
        if "result" in data and len(data) == 1:
            return data["result"]

        return data

    if data is not None:
        return data

    content = [
        item.text
        for item in result.content
        if hasattr(item, "text")
    ]

    text_result = "\n".join(content)

    try:
        return json.loads(text_result)
    except (json.JSONDecodeError, TypeError):
        return text_result or None


def build_tool_error(message):
    """Create a consistent tool error response."""

    return json.dumps({
        "error": True,
        "message": message
    })


# --------------------------------------------------
# PDF Report Generation
# --------------------------------------------------

async def generate_stock_report(session, metrics):
    """Generate a PDF report using actual MCP analysis results."""

    ticker = metrics.get("ticker")
    period = metrics.get("period", "1y")

    if not ticker:
        logger.warning("Cannot generate report: ticker missing.")
        return False

    try:
        logger.info("Generating stock chart...")

        chart_result = await session.call_tool(
            "generate_chart",
            arguments={
                "ticker": ticker,
                "period": period
            }
        )

        if chart_result.is_error:
            logger.error("Chart generation failed. PDF not generated.")
            return False

        chart_path = get_tool_value(chart_result)

        if isinstance(chart_path, dict):
            chart_path = chart_path.get("result")

        if not isinstance(chart_path, str) or not chart_path:
            logger.error("Invalid chart path. PDF not generated.")
            return False

        logger.info("Generating PDF report...")

        pdf_path = generate_pdf_report(
            ticker=ticker,
            period=period,
            metrics=metrics,
            chart_path=chart_path
        )

        logger.info("PDF report generated: %s", pdf_path)
        return True

    except Exception:
        logger.exception("Report generation failed.")
        return False


def generate_comparison_report(comparison_data, period="1y"):
    """Generate a comparison PDF report using actual MCP compare_stocks output."""

    if not isinstance(comparison_data, dict):
        logger.warning("Cannot generate comparison report: invalid payload.")
        return False

    metrics = comparison_data.get("metrics")
    correlation = comparison_data.get("correlation") or {}
    chart_path = comparison_data.get("chart_path")

    if not isinstance(metrics, dict) or not metrics:
        logger.warning("Cannot generate comparison report: metrics missing.")
        return False

    if not isinstance(correlation, dict):
        logger.warning("Cannot generate comparison report: invalid correlation.")
        return False

    tickers = list(metrics.keys())

    if len(tickers) < 2:
        logger.warning(
            "Cannot generate comparison report: fewer than two tickers."
        )
        return False

    safe_period = period.strip() if isinstance(period, str) and period.strip() else "1y"

    if chart_path is not None and not isinstance(chart_path, str):
        logger.warning("Invalid comparison chart path; generating PDF without chart.")
        chart_path = None

    try:
        logger.info("Generating comparison PDF report...")

        pdf_path = generate_comparison_pdf_report(
            tickers=tickers,
            period=safe_period,
            comparison_metrics=metrics,
            correlation=correlation,
            chart_path=chart_path
        )

        logger.info("Comparison PDF report generated: %s", pdf_path)
        return True

    except Exception:
        logger.exception("Comparison report generation failed.")
        return False


# --------------------------------------------------
# Main Financial Analyst
# --------------------------------------------------

async def ask_analyst(question: str):
    """Answer financial questions using Groq and MCP tools."""

    if not question or not question.strip():
        return "Please enter a valid question."

    try:
        async with stdio_client(server_params) as (read, write):

            async with ClientSession(read, write) as session:

                await session.initialize()

                # Discover MCP tools
                mcp_tools = await session.list_tools()

                groq_tools = convert_mcp_tools(mcp_tools.tools)

                available_tools = {
                    tool.name for tool in mcp_tools.tools
                }

                messages = [
                    {
                        "role": "system",
                        "content": FINANCIAL_ANALYST_PROMPT
                    },
                    {
                        "role": "user",
                        "content": question.strip()
                    }
                ]

                # Prevent duplicate PDF generation per request
                report_generated = False
                comparison_report_generated = False

                # Tool-calling loop
                for _ in range(MAX_TOOL_ROUNDS):

                    try:
                        response = await groq_client.chat.completions.create(
                            model=MODEL,
                            messages=messages,
                            tools=groq_tools,
                            tool_choice="auto"
                        )

                    except Exception:
                        logger.exception("Groq API request failed.")
                        return "Unable to communicate with the AI service."

                    if not response.choices:
                        return "The AI service returned an empty response."

                    assistant_message = response.choices[0].message

                    messages.append(
                        assistant_message.model_dump(
                            exclude_none=True
                        )
                    )

                    # Return final answer
                    if not assistant_message.tool_calls:
                        return (
                            assistant_message.content
                            or "No response generated."
                        )

                    # Execute requested MCP tools
                    for tool_call in assistant_message.tool_calls:

                        tool_name = tool_call.function.name

                        logger.info("Calling MCP tool: %s", tool_name)

                        if tool_name not in available_tools:
                            tool_output = build_tool_error(
                                f"Unknown MCP tool: {tool_name}"
                            )

                        else:
                            # Parse tool arguments
                            try:
                                tool_arguments = json.loads(
                                    tool_call.function.arguments
                                )

                                if not isinstance(tool_arguments, dict):
                                    raise ValueError(
                                        "Tool arguments must be a JSON object."
                                    )

                            except (
                                json.JSONDecodeError,
                                TypeError,
                                ValueError
                            ):
                                tool_output = build_tool_error(
                                    "Invalid tool arguments."
                                )

                            else:
                                try:
                                    result = await session.call_tool(
                                        tool_name,
                                        arguments=tool_arguments
                                    )

                                    tool_output = extract_tool_result(result)

                                    # Generate one PDF after successful analysis
                                    if (
                                        tool_name == "analyze_stock"
                                        and not result.is_error
                                        and not report_generated
                                    ):
                                        metrics = get_tool_value(result)

                                        if isinstance(metrics, dict):
                                            report_generated = (
                                                await generate_stock_report(
                                                    session,
                                                    metrics
                                                )
                                            )
                                        else:
                                            logger.warning(
                                                "Could not extract stock metrics. "
                                                "PDF not generated."
                                            )

                                    elif (
                                        tool_name == "compare_stocks"
                                        and not result.is_error
                                        and not comparison_report_generated
                                    ):
                                        comparison_data = get_tool_value(result)

                                        if isinstance(comparison_data, dict):
                                            requested_period = tool_arguments.get(
                                                "period", "1y"
                                            )
                                            comparison_report_generated = (
                                                generate_comparison_report(
                                                    comparison_data,
                                                    period=requested_period
                                                )
                                            )
                                        else:
                                            logger.warning(
                                                "Could not extract comparison data. "
                                                "Comparison PDF not generated."
                                            )

                                except Exception:
                                    logger.exception(
                                        "MCP tool execution failed: %s",
                                        tool_name
                                    )

                                    tool_output = build_tool_error(
                                        f"Execution failed for {tool_name}."
                                    )

                        # Send tool result back to Groq
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_output
                        })

                return (
                    "The tool-calling limit was reached. "
                    "Please try a simpler question."
                )

    except Exception:
        logger.exception("Financial analyst workflow failed.")

        return (
            "The financial analyst encountered an error. "
            "Check the terminal logs for details."
        )


# --------------------------------------------------
# Application Entry Point
# --------------------------------------------------

async def main():

    user_question = input(
        "\nAsk the Financial Analyst: "
    ).strip()

    if not user_question:
        print("Please enter a question.")
        return

    answer = await ask_analyst(user_question)

    print("\nFinancial Analyst:\n")
    print(answer)


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nApplication stopped by user.")
