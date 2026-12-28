import { apiRequest } from "@/lib/api/client";
import { createClientId } from "@/lib/utils";
import type {
  AppointmentCreateRequest,
  AppointmentResponse,
  AvailabilitySlotResponse,
  WorkflowConfirmationResponse,
  WorkflowStartResponse,
} from "@/lib/types";

export function listMyAppointments(): Promise<AppointmentResponse[]> {
  return apiRequest<AppointmentResponse[]>("/api/v1/appointments/", {
    method: "GET",
  });
}

export function createAppointment(
  payload: AppointmentCreateRequest,
  idempotencyKey = createClientId()
): Promise<AppointmentResponse> {
  return apiRequest<AppointmentResponse>("/api/v1/appointments/", {
    method: "POST",
    body: payload,
    headers: {
      "Idempotency-Key": idempotencyKey,
    },
  });
}

export function cancelAppointment(
  appointmentId: string
): Promise<AppointmentResponse> {
  return apiRequest<AppointmentResponse>(
    `/api/v1/appointments/${appointmentId}/cancel`,
    {
      method: "PATCH",
    }
  );
}

export function rescheduleAppointment(
  appointmentId: string,
  payload: AppointmentCreateRequest
): Promise<AppointmentResponse> {
  return apiRequest<AppointmentResponse>(
    `/api/v1/appointments/${appointmentId}/reschedule`,
    {
      method: "PATCH",
      body: payload,
    }
  );
}

export function getDoctorAvailability(
  doctorId: string,
  appointmentDate: string
): Promise<AvailabilitySlotResponse[]> {
  const params = new URLSearchParams({
    doctor_id: doctorId,
    appointment_date: appointmentDate,
  });
  return apiRequest<AvailabilitySlotResponse[]>(
    `/api/v1/appointments/availability?${params.toString()}`,
    {
      method: "GET",
    }
  );
}

// Optional LangGraph workflow endpoints (available for future toggle; require UUID thread_id)
export function startBookingWorkflow(
  payload: AppointmentCreateRequest
): Promise<WorkflowStartResponse> {
  return apiRequest<WorkflowStartResponse>(
    "/api/v1/appointments/workflows/booking",
    {
      method: "POST",
      body: payload,
    }
  );
}

export function startCancellationWorkflow(
  appointmentId: string
): Promise<WorkflowStartResponse> {
  const params = new URLSearchParams({ appointment_id: appointmentId });
  return apiRequest<WorkflowStartResponse>(
    `/api/v1/appointments/workflows/cancellation?${params.toString()}`,
    {
      method: "POST",
    }
  );
}

export function startReschedulingWorkflow(
  appointmentId: string,
  payload: AppointmentCreateRequest
): Promise<WorkflowStartResponse> {
  return apiRequest<WorkflowStartResponse>(
    `/api/v1/appointments/workflows/rescheduling/${appointmentId}`,
    {
      method: "POST",
      body: payload,
    }
  );
}

export function confirmWorkflow(
  threadId: string,
  confirmed: boolean
): Promise<WorkflowConfirmationResponse> {
  return apiRequest<WorkflowConfirmationResponse>(
    `/api/v1/appointments/workflows/${threadId}/confirmation`,
    {
      method: "POST",
      body: { confirmed },
    }
  );
}
