
import asyncio
from fastmcp import Client

from app.mcp_server.server import mcp


async def main():
    async with Client(mcp) as client:
        result = await client.call_tool(
            "clinic_information",
            {"clinic_id": "invalid-test-id"},
        )

        print("\nMCP tool execution result:")
        print(result.data)

        assert result.data == {
            "error": "Invalid clinic ID."
        }

        print("\nMCP tool execution test passed.")


if __name__ == "__main__":
    asyncio.run(main())
