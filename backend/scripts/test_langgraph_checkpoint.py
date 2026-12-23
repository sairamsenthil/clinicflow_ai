
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command

from app.core.config import settings
from app.agent.graph import build_receptionist_graph


def create_test_state():
    start_at = datetime.now(timezone.utc) + timedelta(days=2)
    end_at = start_at + timedelta(minutes=30)

    return {
        "messages": [],
        "user_message": "Book an appointment with Dr. Arun Kumar.",
        "intent": "book_appointment",
        "user_id": "test-user",
        "clinic_id": "test-clinic",
        "user_role": "patient",
        "specialisation_name": None,
        "doctor_name": "Dr. Arun Kumar",
        "doctor_id": "00000000-0000-0000-0000-000000000001",
        "appointment_date": start_at.date().isoformat(),
        "appointment_start_at": start_at.isoformat(),
        "appointment_end_at": end_at.isoformat(),
        "idempotency_key": None,
        "appointment_id": None,
        "tool_result": None,
        "requires_confirmation": False,
        "confirmation_status": "not_required",
        "response": "",
        "error": None,
    }


def test_confirmation(graph):
    config = {
        "configurable": {
            "thread_id": str(uuid4()),
        }
    }

    graph.invoke(create_test_state(), config)

    result = graph.invoke(
        Command(resume=True),
        config,
    )

    assert result["confirmation_status"] == "confirmed"
    assert result["requires_confirmation"] is False

    print("Patient confirmation test passed.")


def test_rejection(graph):
    config = {
        "configurable": {
            "thread_id": str(uuid4()),
        }
    }

    graph.invoke(create_test_state(), config)

    result = graph.invoke(
        Command(resume=False),
        config,
    )

    assert result["confirmation_status"] == "rejected"
    assert result["requires_confirmation"] is False

    print("Patient rejection test passed.")


def main():
    database_url = settings.DATABASE_URL.replace(
        "postgresql+psycopg://",
        "postgresql://",
        1,
    )

    with ConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=2,
        kwargs={"autocommit": True},
    ) as pool:

        checkpointer = PostgresSaver(pool)
        checkpointer.setup()

        graph = build_receptionist_graph(
            checkpointer=checkpointer
        )

        test_confirmation(graph)
        test_rejection(graph)

    print("All booking resumption tests passed.")


if __name__ == "__main__":
    main()
