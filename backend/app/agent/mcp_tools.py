
from typing import Any


async def get_clinic_information_tool(
    mcp_client: Any,
    clinic_id: str,
) -> dict:
    result = await mcp_client.call_tool(
        "clinic_information",
        {"clinic_id": clinic_id},
    )
    return result.data or {
        "error": "Unable to retrieve clinic information."
    }


async def get_clinic_specialisations_tool(
    mcp_client: Any,
    clinic_id: str,
) -> dict:
    result = await mcp_client.call_tool(
        "clinic_specialisations",
        {"clinic_id": clinic_id},
    )
    return result.data or {
        "error": "Unable to retrieve specialisations."
    }


async def get_clinic_holidays_tool(
    mcp_client: Any,
    clinic_id: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    arguments = {
        "clinic_id": clinic_id,
        "start_date": start_date,
        "end_date": end_date,
    }

    result = await mcp_client.call_tool(
        "clinic_holidays",
        arguments,
    )

    return result.data or {
        "error": "Unable to retrieve clinic holidays."
    }
