"use client";

import { useEffect, useState } from "react";
import { Calendar, RefreshCw } from "lucide-react";
import type {
  AppointmentCreateRequest,
  AvailabilitySlotResponse,
  DoctorResponse,
  SavedDoctorDirectoryEntry,
} from "@/lib/types";
import { listDoctors } from "@/lib/api/doctors";
import { getDoctorAvailability } from "@/lib/api/appointments";
import { ApiError } from "@/lib/api/client";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { SlotPicker } from "@/components/features/doctors/slot-picker";
import {
  formatDate,
  formatTimeRange,
  getTodayDateInputValue,
} from "@/lib/format";
import { createClientId } from "@/lib/utils";

function BookingModalBody({
  onClose,
  onBook,
  defaultDoctorId,
}: {
  onClose: () => void;
  onBook: (
    payload: AppointmentCreateRequest,
    idempotencyKey: string
  ) => Promise<unknown>;
  defaultDoctorId: string;
}) {
  const [doctors, setDoctors] = useState<DoctorResponse[]>([]);
  const [doctorsLoading, setDoctorsLoading] = useState(true);
  const [doctorsError, setDoctorsError] = useState("");

  const [doctorId, setDoctorId] = useState(defaultDoctorId);
  const [date, setDate] = useState(() => getTodayDateInputValue());
  const [slots, setSlots] = useState<AvailabilitySlotResponse[]>([]);
  const [loadingSlots, setLoadingSlots] = useState(Boolean(defaultDoctorId));
  const [slotsError, setSlotsError] = useState("");
  const [searched, setSearched] = useState(false);
  const [selectedSlot, setSelectedSlot] =
    useState<AvailabilitySlotResponse | null>(null);
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [idempotencyKey] = useState(() => createClientId());
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let active = true;
    listDoctors()
      .then((list) => {
        if (!active) return;
        const safe = Array.isArray(list) ? list : [];
        setDoctors(safe);
        setDoctorsError("");
        setDoctorId((prev) => {
          const resolved = prev || safe[0]?.doctor_id || "";
          if (resolved && !prev) setLoadingSlots(true);
          return resolved;
        });
      })
      .catch((err) => {
        if (!active) return;
        setDoctorsError(
          err instanceof ApiError
            ? err.detail
            : "Unable to load clinic doctors."
        );
      })
      .finally(() => {
        if (active) setDoctorsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!doctorId || !date) return;
    let active = true;
    getDoctorAvailability(doctorId, date)
      .then((list) => {
        if (!active) return;
        setSlots(Array.isArray(list) ? list : []);
        setSlotsError("");
        setSearched(true);
      })
      .catch((err) => {
        if (!active) return;
        setSlots([]);
        setSearched(true);
        setSlotsError(
          err instanceof ApiError
            ? err.detail
            : "Unable to check availability right now."
        );
      })
      .finally(() => {
        if (active) setLoadingSlots(false);
      });
    return () => {
      active = false;
    };
  }, [doctorId, date, reloadTick]);

  function handleSelectDoctor(nextId: string) {
    setDoctorId(nextId);
    setSelectedSlot(null);
    setSubmitError("");
    setSlotsError("");
    setSearched(false);
    setLoadingSlots(Boolean(nextId && date));
  }

  function handleDateChange(nextDate: string) {
    setDate(nextDate);
    setSelectedSlot(null);
    setSubmitError("");
    setSlotsError("");
    setSearched(false);
    setLoadingSlots(Boolean(doctorId && nextDate));
  }

  async function handleConfirmBooking() {
    if (!doctorId || !selectedSlot) {
      setSubmitError("Please select a doctor and available time slot.");
      return;
    }
    setSubmitting(true);
    setSubmitError("");
    try {
      await onBook(
        {
          doctor_id: doctorId,
          start_at: selectedSlot.start_at,
          end_at: selectedSlot.end_at,
        },
        idempotencyKey || createClientId()
      );
      onClose();
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Failed to book appointment."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title="Book an appointment"
      description="Choose a doctor, pick a date and time slot, and confirm directly."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={() => void handleConfirmBooking()}
            loading={submitting}
            disabled={!selectedSlot || !doctorId}
          >
            Confirm booking
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {doctorsError && <Alert variant="error">{doctorsError}</Alert>}

        <div className="space-y-1.5">
          <label
            htmlFor="booking-doctor-select"
            className="block text-xs font-medium text-slate-700"
          >
            Doctor
          </label>
          <select
            id="booking-doctor-select"
            value={doctorId}
            disabled={doctorsLoading || doctors.length === 0}
            onChange={(e) => handleSelectDoctor(e.target.value)}
            className="flex h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-900 transition-colors hover:border-slate-300 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20 disabled:cursor-not-allowed disabled:bg-slate-50"
          >
            {doctorsLoading ? (
              <option value="">Loading doctors…</option>
            ) : doctors.length === 0 ? (
              <option value="">No active doctors found</option>
            ) : (
              doctors.map((doc) => (
                <option key={doc.doctor_id} value={doc.doctor_id}>
                  {doc.doctor_name}
                  {doc.specialisation ? ` — ${doc.specialisation}` : ""} (
                  {doc.appointment_duration_minutes} min)
                </option>
              ))
            )}
          </select>
        </div>

        <div className="flex items-end gap-2">
          <div className="flex-1 space-y-1.5">
            <label
              htmlFor="booking-date"
              className="block text-xs font-medium text-slate-700"
            >
              Date
            </label>
            <div className="relative">
              <Calendar className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <Input
                id="booking-date"
                type="date"
                value={date}
                min={getTodayDateInputValue()}
                onChange={(e) => handleDateChange(e.target.value)}
                className="pl-8"
              />
            </div>
          </div>
          <Button
            variant="secondary"
            disabled={!doctorId || loadingSlots}
            onClick={() => {
              setSelectedSlot(null);
              setSlotsError("");
              setSearched(false);
              setLoadingSlots(true);
              setReloadTick((t) => t + 1);
            }}
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loadingSlots ? "animate-spin" : ""}`}
            />
            Refresh
          </Button>
        </div>

        {slotsError && <Alert variant="error">{slotsError}</Alert>}

        <SlotPicker
          slots={slots}
          loading={loadingSlots}
          searched={searched}
          selectedSlot={selectedSlot}
          onSelect={setSelectedSlot}
        />

        {selectedSlot && (
          <Alert variant="info" title="Selected slot">
            {formatDate(selectedSlot.start_at)} ·{" "}
            {formatTimeRange(selectedSlot.start_at, selectedSlot.end_at)} (IST)
          </Alert>
        )}

        {submitError && <Alert variant="error">{submitError}</Alert>}
      </div>
    </Dialog>
  );
}

export function BookingModal({
  open,
  onClose,
  onBook,
  defaultDoctorId = "",
}: {
  open: boolean;
  onClose: () => void;
  onBook: (
    payload: AppointmentCreateRequest,
    idempotencyKey: string
  ) => Promise<unknown>;
  savedDoctors?: SavedDoctorDirectoryEntry[];
  defaultDoctorId?: string;
}) {
  if (!open) return null;
  return (
    <BookingModalBody
      key={defaultDoctorId || "new"}
      onClose={onClose}
      onBook={onBook}
      defaultDoctorId={defaultDoctorId}
    />
  );
}
