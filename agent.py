
import os
import asyncio
import json

from dotenv import load_dotenv
from groq import Groq

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from prompts import FINANCIAL_ANALYST_PROMPT

# Load environment variables from .env
load_dotenv()

# Initialize Groq client
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found. Check your .env file.")

groq_client = Groq(api_key=api_key)

# Configure MCP server
server_params = StdioServerParameters(
    command="python",
    args=["server.py"],
    env=None
)


async def connect_to_mcp():
    """Connect to the financial analyst MCP server."""

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()

            print("\nConnected to Financial Analyst MCP Server")
            print("\nAvailable tools:")

            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

            return tools.tools


if __name__ == "__main__":
    asyncio.run(connect_to_mcp())
