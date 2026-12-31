import pytest

from app.services.observability.trace_store import (
    TraceStore,
    get_current_trace,
    set_current_trace,
    reset_current_trace,
    record_stage,
    record_rag_pipeline,
    record_mcp_call,
)


@pytest.fixture
def store():
    return TraceStore()


@pytest.fixture
def trace(store):
    return store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conversation-1",
        message="Book an appointment",
    )

def test_start_trace_creates_default_fields(store):
    trace = store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conversation-1",
        message="Hello",
    )

    assert trace["clinic_id"] == "clinic-1"
    assert trace["user_id"] == "user-1"
    assert trace["user_message"] == "Hello"
    assert trace["status"] == "running"
    assert trace["steps"] == []
    assert trace["rag"] is None
    assert trace["mcp_calls"] == []
    assert trace["ended_at"] is None


def test_start_trace_uses_custom_trace_id(store):
    trace = store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conversation-1",
        message="Hello",
        trace_id="custom-trace",
    )

    assert trace["trace_id"] == "custom-trace"


def test_contextvar_set_get_and_reset(trace):
    token = set_current_trace(trace)

    assert get_current_trace() is trace

    reset_current_trace(token)

    assert get_current_trace() is None


def test_record_stage_without_active_trace_does_nothing():
    record_stage(stage="node", name="classify_intent")

    assert get_current_trace() is None


def test_record_rag_without_active_trace_does_nothing():
    record_rag_pipeline({"sources": []})

    assert get_current_trace() is None


def test_record_mcp_without_active_trace_does_nothing():
    record_mcp_call(
        tool_name="get_clinic_info",
        arguments={},
        result_summary="OK",
        duration_ms=10,
    )

    assert get_current_trace() is None

def test_add_step_records_execution_details(store, trace):
    store.add_step(
        trace,
        stage="operational",
        name="validate_booking",
        duration_ms=12.345,
        input_summary={"doctor_id": "doctor-1"},
        output_summary={"valid": True},
        metadata={"source": "test"},
    )

    step = trace["steps"][0]

    assert step["stage"] == "operational"
    assert step["name"] == "validate_booking"
    assert step["duration_ms"] == 12.35
    assert step["input_summary"] == {"doctor_id": "doctor-1"}
    assert step["output_summary"] == {"valid": True}
    assert step["metadata"] == {"source": "test"}
    assert step["status"] == "ok"


def test_add_node_step_tracks_unique_executed_nodes(store, trace):
    store.add_step(trace, stage="node", name="classify_intent")
    store.add_step(trace, stage="node", name="classify_intent")
    store.add_step(trace, stage="node", name="book_appointment")

    assert trace["executed_nodes"] == [
        "classify_intent",
        "book_appointment",
    ]


def test_add_intent_step_extracts_non_null_entities(store, trace):
    store.add_step(
        trace,
        stage="intent",
        name="classify_intent",
        output_summary={
            "intent": "booking",
            "doctor": "Dr Arun",
            "date": None,
            "error": "ignored",
        },
    )

    assert trace["extracted_entities"] == {
        "intent": "booking",
        "doctor": "Dr Arun",
    }


def test_add_context_and_llm_steps(store, trace):
    context = {"clinic_name": "SmileCare"}
    llm = {"model": "qwen3:8b"}

    store.add_step(
        trace,
        stage="context",
        name="assemble_context",
        output_summary=context,
    )
    store.add_step(
        trace,
        stage="llm",
        name="generate_response",
        output_summary=llm,
    )

    assert trace["context_assembly"] == context
    assert trace["llm_execution"] == llm


def test_record_stage_with_active_trace(store, trace):
    token = set_current_trace(trace)

    try:
        record_stage(
            stage="node",
            name="classify_intent",
            duration_ms=5,
        )
    finally:
        reset_current_trace(token)

    assert len(trace["steps"]) == 1
    assert trace["steps"][0]["name"] == "classify_intent"


def test_record_rag_pipeline_with_active_trace(store, trace):
    token = set_current_trace(trace)
    rag_data = {"sources": ["DOC-01"]}

    try:
        record_rag_pipeline(rag_data)
    finally:
        reset_current_trace(token)

    assert trace["rag"] == rag_data

def test_add_mcp_call_records_details_and_redacts_secrets(store, trace):
    store.add_mcp_call(
        trace,
        tool_name="get_clinic_info",
        arguments={
            "clinic_id": "clinic-1",
            "token": "abc123",
            "password": "secret123",
            "secret": "hidden",
            "authorization": "Bearer xyz",
        },
        result_summary={"name": "SmileCare"},
        duration_ms=10.567,
    )

    call = trace["mcp_calls"][0]

    assert call["tool_name"] == "get_clinic_info"
    assert call["arguments"]["clinic_id"] == "clinic-1"
    assert call["arguments"]["token"] == "***"
    assert call["arguments"]["password"] == "***"
    assert call["arguments"]["secret"] == "***"
    assert call["arguments"]["authorization"] == "***"
    assert call["duration_ms"] == 10.57
    assert call["status"] == "ok"


def test_record_mcp_call_with_active_trace(store, trace):
    token = set_current_trace(trace)

    try:
        record_mcp_call(
            tool_name="get_specialisations",
            arguments={"clinic_id": "clinic-1"},
            result_summary=["General Dentistry"],
            duration_ms=8,
        )
    finally:
        reset_current_trace(token)

    assert len(trace["mcp_calls"]) == 1
    assert trace["mcp_calls"][0]["tool_name"] == "get_specialisations"


def test_add_mcp_call_supports_empty_arguments(store, trace):
    store.add_mcp_call(
        trace,
        tool_name="get_holidays",
        arguments=None,
        result_summary=[],
        duration_ms=2,
    )

    assert trace["mcp_calls"][0]["arguments"] == {}


def test_add_step_records_error_and_parent(store, trace):
    store.add_step(
        trace,
        stage="node",
        name="book_appointment",
        status="error",
        error="Booking failed",
        parent="validate_booking",
    )

    step = trace["steps"][0]

    assert step["status"] == "error"
    assert step["error"] == "Booking failed"
    assert step["parent"] == "validate_booking"


def test_finish_trace_records_successful_result(store, trace):
    store.finish_trace(
        trace,
        total_duration_ms=125.678,
        result={
            "intent": "booking",
            "workflow_action": "create_appointment",
            "appointment_created": True,
            "requires_confirmation": True,
            "response": "Appointment booked",
        },
    )

    assert trace["status"] == "ok"
    assert trace["ended_at"] is not None
    assert trace["total_duration_ms"] == 125.68
    assert trace["intent"] == "booking"
    assert trace["workflow_action"] == "create_appointment"
    assert trace["appointment_created"] is True
    assert trace["requires_confirmation"] is True
    assert trace["response"] == "Appointment booked"
    assert trace["response_preview"] == "Appointment booked"


def test_finish_trace_records_error(store, trace):
    store.finish_trace(
        trace,
        status="error",
        total_duration_ms=20,
        error="Workflow failed",
    )

    assert trace["status"] == "error"
    assert trace["error"] == "Workflow failed"
    assert trace["total_duration_ms"] == 20


def test_finish_trace_truncates_response_preview(store, trace):
    response = "A" * 300

    store.finish_trace(
        trace,
        result={"response": response},
    )

    assert trace["response"] == response
    assert len(trace["response_preview"]) == 240


def test_finish_trace_detects_interruption(store, trace):
    store.finish_trace(
        trace,
        result={"__interrupt__": [{"value": "confirmation"}]},
    )

    assert trace["interrupted"] is True


def test_finish_trace_adds_policy_rag_fallback(store, trace):
    store.finish_trace(
        trace,
        result={
            "intent": "policy_question",
            "tool_result": {
                "sources": ["DOC-01"],
                "generation_status": "success",
                "citation_validation": True,
            },
        },
    )

    assert trace["rag"]["original_query"] == "Book an appointment"
    assert trace["rag"]["sources"] == ["DOC-01"]
    assert trace["rag"]["generation_status"] == "success"
    assert trace["rag"]["citation_validation"] is True
    assert trace["rag"]["candidates"] == []
    assert trace["rag"]["counts"] == {}


def test_finish_trace_preserves_existing_rag_data(store, trace):
    existing_rag = {"sources": ["DOC-02"]}
    store.set_rag_data(trace, existing_rag)

    store.finish_trace(
        trace,
        result={
            "intent": "policy_question",
            "tool_result": {"sources": ["DOC-01"]},
        },
    )

    assert trace["rag"] == existing_rag

def test_list_traces_filters_by_clinic(store):
    store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conv-1",
        message="Clinic one",
    )
    store.start_trace(
        clinic_id="clinic-2",
        user_id="user-2",
        conversation_id="conv-2",
        message="Clinic two",
    )

    results = store.list_traces(clinic_id="clinic-1")

    assert len(results) == 1
    assert results[0]["user_message"] == "Clinic one"


def test_list_traces_filters_by_user_conversation_and_status(store, trace):
    store.finish_trace(trace, status="error")

    results = store.list_traces(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conversation-1",
        status="error",
    )

    assert len(results) == 1
    assert results[0]["status"] == "error"

    assert store.list_traces(
        clinic_id="clinic-1",
        user_id="other-user",
    ) == []


def test_list_traces_filters_by_intent_and_search(store):
    trace = store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conv-1",
        message="Find a dentist",
    )
    store.finish_trace(
        trace,
        result={
            "intent": "doctor_search",
            "response": "Dr Arun Kumar is available",
        },
    )

    assert len(store.list_traces(
        clinic_id="clinic-1",
        intent="doctor_search",
    )) == 1

    assert len(store.list_traces(
        clinic_id="clinic-1",
        q="ARUN",
    )) == 1

    assert store.list_traces(
        clinic_id="clinic-1",
        q="missing",
    ) == []


def test_list_traces_respects_limit(store):
    for index in range(5):
        store.start_trace(
            clinic_id="clinic-1",
            user_id="user-1",
            conversation_id=f"conv-{index}",
            message=f"Message {index}",
        )

    results = store.list_traces(
        clinic_id="clinic-1",
        limit=2,
    )

    assert len(results) == 2


def test_list_traces_returns_summary_fields(store, trace):
    store.add_step(trace, stage="node", name="classify_intent")
    store.set_rag_data(trace, {"sources": ["DOC-01"]})
    store.add_mcp_call(
        trace,
        tool_name="get_clinic_info",
        arguments={},
        result_summary="OK",
        duration_ms=5,
    )

    result = store.list_traces(clinic_id="clinic-1")[0]

    assert result["has_rag"] is True
    assert result["mcp_call_count"] == 1
    assert result["step_count"] == 1

def test_get_trace_enforces_clinic_and_user_isolation(store, trace):
    trace_id = trace["trace_id"]

    result = store.get_trace(
        trace_id=trace_id,
        clinic_id="clinic-1",
        user_id="user-1",
    )

    assert result is not None
    assert result["trace_id"] == trace_id
    assert result["user_id"] == "user-1"

    assert store.get_trace(
        trace_id=trace_id,
        clinic_id="clinic-2",
    ) is None

    assert store.get_trace(
        trace_id=trace_id,
        clinic_id="clinic-1",
        user_id="other-user",
    ) is None


def test_get_trace_allows_clinic_scoped_access(store, trace):
    result = store.get_trace(
        trace_id=trace["trace_id"],
        clinic_id="clinic-1",
    )

    assert result is not None
    assert result["trace_id"] == trace["trace_id"]


def test_get_analytics_calculates_metrics(store):
    first = store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conv-1",
        message="Find a doctor",
    )
    store.finish_trace(
        first,
        total_duration_ms=100,
        result={
            "intent": "doctor_search",
            "response": "Doctor found",
        },
    )

    second = store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conv-1",
        message="Book appointment",
    )
    store.set_rag_data(second, {"sources": ["DOC-01"]})
    store.finish_trace(
        second,
        status="error",
        total_duration_ms=200,
        result={
            "intent": "booking",
            "appointment_created": True,
        },
    )

    analytics = store.get_analytics(clinic_id="clinic-1")

    assert analytics["total_requests"] == 2
    assert analytics["total_conversations"] == 1
    assert analytics["successful_requests"] == 1
    assert analytics["failed_requests"] == 1
    assert analytics["rag_requests"] == 1
    assert analytics["bookings_completed"] == 1
    assert analytics["avg_response_time_ms"] == 150
    assert analytics["requests_by_intent"] == {
        "doctor_search": 1,
        "booking": 1,
    }


def test_get_analytics_filters_by_user_and_clinic(store):
    store.start_trace(
        clinic_id="clinic-1",
        user_id="user-1",
        conversation_id="conv-1",
        message="First",
    )
    store.start_trace(
        clinic_id="clinic-1",
        user_id="user-2",
        conversation_id="conv-2",
        message="Second",
    )
    store.start_trace(
        clinic_id="clinic-2",
        user_id="user-1",
        conversation_id="conv-3",
        message="Third",
    )

    analytics = store.get_analytics(
        clinic_id="clinic-1",
        user_id="user-1",
    )

    assert analytics["total_requests"] == 1
    assert analytics["total_conversations"] == 1


def test_get_analytics_handles_empty_store(store):
    analytics = store.get_analytics(clinic_id="clinic-1")

    assert analytics["total_requests"] == 0
    assert analytics["avg_response_time_ms"] == 0.0
    assert analytics["requests_by_intent"] == {}


def test_trace_store_respects_maximum_retention():
    store = TraceStore(max_traces=2)

    for index in range(3):
        store.start_trace(
            clinic_id="clinic-1",
            user_id="user-1",
            conversation_id=f"conv-{index}",
            message=f"Message {index}",
        )

    results = store.list_traces(clinic_id="clinic-1")

    assert len(results) == 2
    assert results[0]["user_message"] == "Message 2"
    assert results[1]["user_message"] == "Message 1"

@pytest.mark.parametrize(
    "filters",
    [
        {"conversation_id": "other-conversation"},
        {"intent": "booking"},
        {"status": "error"},
    ],
)
def test_list_traces_excludes_filter_mismatches(store, trace, filters):
    store.finish_trace(
        trace,
        result={"intent": "doctor_search"},
    )

    results = store.list_traces(
        clinic_id="clinic-1",
        **filters,
    )

    assert results == []