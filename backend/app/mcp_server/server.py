
from fastmcp import FastMCP
from fastmcp.dependencies import Depends

from app.db.session import SessionLocal
from app.mcp_server.tools.clinic_tools import (
    get_clinic_information,
    get_clinic_specialisations,
    get_clinic_holidays,
)


def create_mcp_server(session_factory=SessionLocal):
    mcp = FastMCP(name="ClinicFlow MCP Server")

    def get_session_factory():
        return session_factory

    @mcp.tool
    def clinic_information(
        clinic_id: str,
        tool_session_factory=Depends(get_session_factory),
    ) -> dict:
        return get_clinic_information(
            clinic_id=clinic_id,
            session_factory=tool_session_factory,
        )

    @mcp.tool
    def clinic_specialisations(
        clinic_id: str,
        tool_session_factory=Depends(get_session_factory),
    ) -> dict:
        return get_clinic_specialisations(
            clinic_id=clinic_id,
            session_factory=tool_session_factory,
        )

    @mcp.tool
    def clinic_holidays(
        clinic_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
        tool_session_factory=Depends(get_session_factory),
    ) -> dict:
        return get_clinic_holidays(
            clinic_id=clinic_id,
            start_date=start_date,
            end_date=end_date,
            session_factory=tool_session_factory,
        )

    return mcp


mcp = create_mcp_server()


if __name__ == "__main__":
    mcp.run()
