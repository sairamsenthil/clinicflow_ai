"use client";

import { useCallback, useEffect, useState } from "react";
import { listDoctors, listSpecialisations } from "@/lib/api/doctors";
import { ApiError } from "@/lib/api/client";
import type { DoctorResponse, SpecialisationResponse } from "@/lib/types";

export function useDoctors(enabled = true) {
  const [doctors, setDoctors] = useState<DoctorResponse[]>([]);
  const [specialisations, setSpecialisations] = useState<
    SpecialisationResponse[]
  >([]);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (!enabled) return;
    setLoading(true);
    setError("");
    try {
      const [docs, specs] = await Promise.all([
        listDoctors(),
        listSpecialisations(),
      ]);
      setDoctors(Array.isArray(docs) ? docs : []);
      setSpecialisations(Array.isArray(specs) ? specs : []);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Unable to load doctors right now."
      );
    } finally {
      setLoading(false);
    }
  }, [enabled]);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    Promise.all([listDoctors(), listSpecialisations()])
      .then(([docs, specs]) => {
        if (!active) return;
        setDoctors(Array.isArray(docs) ? docs : []);
        setSpecialisations(Array.isArray(specs) ? specs : []);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.detail
            : "Unable to load doctors right now."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [enabled]);

  return {
    doctors,
    specialisations,
    loading,
    error,
    refresh,
  };
}
