"use client";

import { useCallback, useEffect, useState } from "react";
import { loadSavedDoctors, saveDoctors } from "@/lib/storage/chat-store";
import type { SavedDoctorDirectoryEntry } from "@/lib/types";
import { shortId } from "@/lib/format";

export function useSavedDoctors(clinicId?: string) {
  const [doctors, setDoctors] = useState<SavedDoctorDirectoryEntry[]>([]);

  useEffect(() => {
    if (!clinicId) return;
    let active = true;
    const loaded = loadSavedDoctors(clinicId);
    queueMicrotask(() => {
      if (active) setDoctors(loaded);
    });
    return () => {
      active = false;
    };
  }, [clinicId]);

  const upsertDoctor = useCallback(
    (entry: SavedDoctorDirectoryEntry) => {
      if (!clinicId) return;
      setDoctors((prev) => {
        const filtered = prev.filter(
          (d) => d.id.toLowerCase() !== entry.id.toLowerCase()
        );
        const next = [entry, ...filtered];
        saveDoctors(clinicId, next);
        return next;
      });
    },
    [clinicId]
  );

  const removeDoctor = useCallback(
    (doctorId: string) => {
      if (!clinicId) return;
      setDoctors((prev) => {
        const next = prev.filter((d) => d.id !== doctorId);
        saveDoctors(clinicId, next);
        return next;
      });
    },
    [clinicId]
  );

  const getDoctorLabel = useCallback(
    (doctorId: string): string => {
      const match = doctors.find(
        (d) => d.id.toLowerCase() === doctorId.toLowerCase()
      );
      return match ? match.label : `Doctor ${shortId(doctorId)}`;
    },
    [doctors]
  );

  return {
    doctors,
    upsertDoctor,
    removeDoctor,
    getDoctorLabel,
  };
}
