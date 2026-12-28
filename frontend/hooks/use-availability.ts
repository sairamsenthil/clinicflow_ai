"use client";

import { useCallback, useState } from "react";
import { getDoctorAvailability } from "@/lib/api/appointments";
import { ApiError } from "@/lib/api/client";
import type { AvailabilitySlotResponse } from "@/lib/types";
import { isValidUuid } from "@/lib/utils";

export function useAvailability() {
  const [slots, setSlots] = useState<AvailabilitySlotResponse[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);

  const fetchSlots = useCallback(
    async (doctorId: string, appointmentDate: string) => {
      setError("");
      setSearched(false);

      if (!isValidUuid(doctorId)) {
        setError("Please enter a valid Doctor UUID.");
        setSlots([]);
        return [];
      }

      if (!appointmentDate) {
        setError("Please choose an appointment date.");
        setSlots([]);
        return [];
      }

      setLoading(true);
      try {
        const result = await getDoctorAvailability(
          doctorId.trim(),
          appointmentDate
        );
        const list = Array.isArray(result) ? result : [];
        setSlots(list);
        setSearched(true);
        return list;
      } catch (err) {
        setSlots([]);
        setSearched(true);
        setError(
          err instanceof ApiError
            ? err.detail
            : "Unable to check availability right now."
        );
        return [];
      } finally {
        setLoading(false);
      }
    },
    []
  );

  const reset = useCallback(() => {
    setSlots([]);
    setError("");
    setSearched(false);
  }, []);

  return {
    slots,
    loading,
    error,
    searched,
    fetchSlots,
    reset,
  };
}
