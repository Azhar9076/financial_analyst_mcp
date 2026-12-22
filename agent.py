
import os
import sys
import json
import asyncio

from dotenv import load_dotenv
from groq import Groq

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from prompts import FINANCIAL_ANALYST_PROMPT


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

    # Check whether MCP tool execution failed
    if result.is_error:
        return json.dumps({
            "error": "MCP tool execution failed"
        })

    # Use structured result if available
    if result.structured_content is not None:
        return json.dumps(
            result.structured_content,
            default=str
        )

    # Otherwise extract text content
    content = []

    for item in result.content:
        if hasattr(item, "text"):
            content.append(item.text)

    return "\n".join(content)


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
