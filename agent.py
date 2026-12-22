
import os
import sys
import json
import asyncio

from dotenv import load_dotenv
from groq import Groq

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from prompts import FINANCIAL_ANALYST_PROMPT
from report import generate_pdf_report


# Load environment variables
load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found. Check your .env file.")

groq_client = Groq(api_key=api_key)


# Groq model configuration
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


# Configure MCP server
server_params = StdioServerParameters(
    command=sys.executable,
    args=["server.py"],
    env=None
)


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


def extract_tool_result(result):
    """Convert MCP results into text for Groq."""

    if result.is_error:
        error_messages = []

        for item in result.content:
            if hasattr(item, "text"):
                error_messages.append(item.text)

        return json.dumps({
            "error": True,
            "message": "\n".join(error_messages)
            or "MCP tool execution failed."
        })

    if result.structured_content is not None:
        return json.dumps(
            result.structured_content,
            default=str
        )

    content = []

    for item in result.content:
        if hasattr(item, "text"):
            content.append(item.text)

    return "\n".join(content)


def get_tool_value(result):
    """Extract structured data or text from an MCP tool result."""

    if result.is_error:
        return None

    data = result.structured_content

    if isinstance(data, dict):
        # Some MCP results wrap the returned value in "result".
        if "result" in data and len(data) == 1:
            return data["result"]

        return data

    if data is not None:
        return data

    content = []

    for item in result.content:
        if hasattr(item, "text"):
            content.append(item.text)

    text_result = "\n".join(content)

    try:
        return json.loads(text_result)
    except (json.JSONDecodeError, TypeError):
        return text_result or None


async def generate_stock_report(session, metrics):
    """Generate a PDF report using actual MCP analysis results."""

    ticker = metrics.get("ticker")
    period = metrics.get("period", "1y")

    if not ticker:
        print("\nCannot generate report: ticker missing.")
        return

    try:
        print("\nGenerating stock chart...")

        chart_result = await session.call_tool(
            "generate_chart",
            arguments={
                "ticker": ticker,
                "period": period
            }
        )

        if chart_result.is_error:
            print("Chart generation failed. PDF not generated.")
            return

        chart_path = get_tool_value(chart_result)

        if isinstance(chart_path, dict):
            chart_path = chart_path.get("result")

        if not isinstance(chart_path, str):
            print("Invalid chart path. PDF not generated.")
            return

        print("Generating PDF report...")

        pdf_path = generate_pdf_report(
            ticker=ticker,
            period=period,
            metrics=metrics,
            chart_path=chart_path
        )

        print(f"\nPDF report generated successfully: {pdf_path}")

    except Exception as error:
        print(f"\nReport generation failed: {error}")


async def ask_analyst(question: str):
    """Answer a financial question using Groq and MCP tools."""

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            await session.initialize()

            # Discover available MCP tools
            mcp_tools = await session.list_tools()
            groq_tools = convert_mcp_tools(mcp_tools.tools)

            messages = [
                {
                    "role": "system",
                    "content": FINANCIAL_ANALYST_PROMPT
                },
                {
                    "role": "user",
                    "content": question
                }
            ]

            # Allow Groq to request and use MCP tools
            for _ in range(5):

                response = groq_client.chat.completions.create(
                    model=MODEL,
                    messages=messages,
                    tools=groq_tools,
                    tool_choice="auto"
                )

                assistant_message = response.choices[0].message

                messages.append(
                    assistant_message.model_dump(exclude_none=True)
                )

                # Return final answer when no more tools are requested
                if not assistant_message.tool_calls:
                    return assistant_message.content or "No response generated."

                # Execute requested MCP tools
                for tool_call in assistant_message.tool_calls:

                    tool_name = tool_call.function.name

                    tool_arguments = json.loads(
                        tool_call.function.arguments
                    )

                    print(f"\nCalling MCP tool: {tool_name}")

                    result = await session.call_tool(
                        tool_name,
                        arguments=tool_arguments
                    )

                    tool_output = extract_tool_result(result)

                    # Generate PDF after successful stock analysis
                    if tool_name == "analyze_stock" and not result.is_error:

                        metrics = get_tool_value(result)

                        if isinstance(metrics, dict):
                            await generate_stock_report(
                                session,
                                metrics
                            )
                        else:
                            print(
                                "\nCould not extract stock metrics. "
                                "PDF not generated."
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


if __name__ == "__main__":

    user_question = input(
        "\nAsk the Financial Analyst: "
    ).strip()

    if not user_question:
        print("Please enter a question.")

    else:
        answer = asyncio.run(
            ask_analyst(user_question)
        )

        print("\nFinancial Analyst:\n")
        print(answer)
