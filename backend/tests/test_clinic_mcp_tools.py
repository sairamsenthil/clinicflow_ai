
from app.mcp_server.tools.clinic_tools import (
    get_clinic_information,
    get_clinic_specialisations,
)


def test_mcp_retrieves_clinic_information(
    db_session,
    clinic_setup,
):
    result = get_clinic_information(
        clinic_id=str(clinic_setup["clinic"].id),
        session_factory=lambda: db_session,
    )

    assert result["clinic_id"] == str(
        clinic_setup["clinic"].id
    )
    assert result["name"] == "Test Dental Clinic"


def test_mcp_retrieves_clinic_specialisations(
    db_session,
    clinic_setup,
):
    result = get_clinic_specialisations(
        clinic_id=str(clinic_setup["clinic"].id),
        session_factory=lambda: db_session,
    )

    assert "specialisations" in result
    assert len(result["specialisations"]) == 1
    assert (
        result["specialisations"][0]["name"]
        == "General Dentistry"
    )

def test_mcp_retrieves_clinic_holidays(db_session, clinic_setup):
    from app.mcp_server.tools.clinic_tools import get_clinic_holidays

    result = get_clinic_holidays(
        clinic_id=str(clinic_setup["clinic"].id),
        session_factory=lambda: db_session,
    )

    assert "holidays" in result
    assert isinstance(result["holidays"], list)

import pytest
from fastmcp import Client
from sqlalchemy.orm import Session

from app.mcp_server.server import create_mcp_server


@pytest.mark.asyncio
async def test_mcp_server_retrieves_clinic_information(
    db_session,
    clinic_setup,
):
    def test_session_factory():
        return Session(
            bind=db_session.connection(),
            join_transaction_mode="create_savepoint",
        )

    test_mcp = create_mcp_server(
        session_factory=test_session_factory,
    )

    async with Client(test_mcp) as client:
        result = await client.call_tool(
            "clinic_information",
            {"clinic_id": str(clinic_setup["clinic"].id)},
        )

    assert result.data["name"] == "Test Dental Clinic"
    assert result.data["clinic_id"] == str(clinic_setup["clinic"].id)
