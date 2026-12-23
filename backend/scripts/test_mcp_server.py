
import asyncio
from fastmcp import Client
from app.mcp_server.server import mcp


async def main():
    async with Client(mcp) as client:
        tools = await client.list_tools()

        print("\nRegistered MCP tools:")

        for tool in tools:
            print(f"\nTool: {tool.name}")
            print(f"Schema: {tool.inputSchema}")

        print(f"\nTotal tools discovered: {len(tools)}")


if __name__ == "__main__":
    asyncio.run(main())
