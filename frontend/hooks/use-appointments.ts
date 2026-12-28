"use client";

import { useCallback, useEffect, useState } from "react";
import {
  cancelAppointment as apiCancel,
  createAppointment as apiCreate,
  listMyAppointments,
  rescheduleAppointment as apiReschedule,
} from "@/lib/api/appointments";
import { ApiError } from "@/lib/api/client";
import type {
  AppointmentCreateRequest,
  AppointmentResponse,
} from "@/lib/types";

export function useAppointments(enabled = true) {
  const [appointments, setAppointments] = useState<AppointmentResponse[]>([]);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState("");

  const fetchAppointments = useCallback(async () => {
    if (!enabled) return;
    setLoading(true);
    setError("");
    try {
      const data = await listMyAppointments();
      setAppointments(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Unable to load your appointments."
      );
    } finally {
      setLoading(false);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    listMyAppointments()
      .then((data) => {
        if (!active) return;
        setAppointments(Array.isArray(data) ? data : []);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.detail
            : "Unable to load your appointments."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [enabled]);

  const book = useCallback(
    async (payload: AppointmentCreateRequest, idempotencyKey?: string) => {
      const created = await apiCreate(payload, idempotencyKey);
      setAppointments((prev) => [created, ...prev]);
      return created;
    },
    []
  );

  const cancel = useCallback(async (appointmentId: string) => {
    const updated = await apiCancel(appointmentId);
    setAppointments((prev) =>
      prev.map((item) => (item.id === appointmentId ? updated : item))
    );
    return updated;
  }, []);

  const reschedule = useCallback(
    async (appointmentId: string, payload: AppointmentCreateRequest) => {
      const updated = await apiReschedule(appointmentId, payload);
      setAppointments((prev) =>
        prev.map((item) => (item.id === appointmentId ? updated : item))
      );
      return updated;
    },
    []
  );

  return {
    appointments,
    loading,
    error,
    refresh: fetchAppointments,
    book,
    cancel,
    reschedule,
  };
}
