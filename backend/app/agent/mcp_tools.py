import time
from typing import Any

from app.services.observability.trace_store import record_mcp_call, record_stage


async def get_clinic_information_tool(
    mcp_client: Any,
    clinic_id: str,
) -> dict:
    started = time.perf_counter()
    args = {"clinic_id": clinic_id}
    try:
        result = await mcp_client.call_tool("clinic_information", args)
        data = result.data or {"error": "Unable to retrieve clinic information."}
        ms = (time.perf_counter() - started) * 1000
        record_mcp_call(
            tool_name="clinic_information",
            arguments=args,
            result_summary=data,
            duration_ms=ms,
            status="error" if data.get("error") else "ok",
            error=data.get("error"),
        )
        record_stage(
            stage="mcp",
            name="mcp:clinic_information",
            status="error" if data.get("error") else "ok",
            duration_ms=ms,
            input_summary=args,
            output_summary=data,
            error=data.get("error"),
        )
        return data
    except Exception as exc:
        ms = (time.perf_counter() - started) * 1000
        record_mcp_call(
            tool_name="clinic_information",
            arguments=args,
            result_summary=None,
            duration_ms=ms,
            status="error",
            error=type(exc).__name__,
        )
        raise


async def get_clinic_specialisations_tool(
    mcp_client: Any,
    clinic_id: str,
) -> dict:
    started = time.perf_counter()
    args = {"clinic_id": clinic_id}
    try:
        result = await mcp_client.call_tool("clinic_specialisations", args)
        data = result.data or {"error": "Unable to retrieve specialisations."}
        ms = (time.perf_counter() - started) * 1000
        record_mcp_call(
            tool_name="clinic_specialisations",
            arguments=args,
            result_summary=data,
            duration_ms=ms,
            status="error" if data.get("error") else "ok",
            error=data.get("error"),
        )
        record_stage(
            stage="mcp",
            name="mcp:clinic_specialisations",
            status="error" if data.get("error") else "ok",
            duration_ms=ms,
            input_summary=args,
            output_summary=data,
            error=data.get("error"),
        )
        return data
    except Exception as exc:
        ms = (time.perf_counter() - started) * 1000
        record_mcp_call(
            tool_name="clinic_specialisations",
            arguments=args,
            result_summary=None,
            duration_ms=ms,
            status="error",
            error=type(exc).__name__,
        )
        raise


async def get_clinic_holidays_tool(
    mcp_client: Any,
    clinic_id: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    started = time.perf_counter()
    arguments = {
        "clinic_id": clinic_id,
        "start_date": start_date,
        "end_date": end_date,
    }
    try:
        result = await mcp_client.call_tool("clinic_holidays", arguments)
        data = result.data or {"error": "Unable to retrieve clinic holidays."}
        ms = (time.perf_counter() - started) * 1000
        record_mcp_call(
            tool_name="clinic_holidays",
            arguments=arguments,
            result_summary=data,
            duration_ms=ms,
            status="error" if data.get("error") else "ok",
            error=data.get("error"),
        )
        record_stage(
            stage="mcp",
            name="mcp:clinic_holidays",
            status="error" if data.get("error") else "ok",
            duration_ms=ms,
            input_summary=arguments,
            output_summary=data,
            error=data.get("error"),
        )
        return data
    except Exception as exc:
        ms = (time.perf_counter() - started) * 1000
        record_mcp_call(
            tool_name="clinic_holidays",
            arguments=arguments,
            result_summary=None,
            duration_ms=ms,
            status="error",
            error=type(exc).__name__,
        )
        raise
