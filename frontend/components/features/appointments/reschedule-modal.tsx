"use client";

import { useState } from "react";
import { Calendar, Search } from "lucide-react";
import type {
  AppointmentCreateRequest,
  AppointmentResponse,
  AvailabilitySlotResponse,
} from "@/lib/types";
import { useAvailability } from "@/hooks/use-availability";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { SlotPicker } from "@/components/features/doctors/slot-picker";
import { formatDateTime, getTodayDateInputValue } from "@/lib/format";

function RescheduleModalBody({
  appointment,
  onClose,
  onReschedule,
}: {
  appointment: AppointmentResponse;
  onClose: () => void;
  onReschedule: (
    appointmentId: string,
    payload: AppointmentCreateRequest
  ) => Promise<unknown>;
}) {
  const [doctorId, setDoctorId] = useState(appointment.doctor_id);
  const [date, setDate] = useState(() => getTodayDateInputValue());
  const [selectedSlot, setSelectedSlot] =
    useState<AvailabilitySlotResponse | null>(null);
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { slots, loading, error, searched, fetchSlots } = useAvailability();

  async function handleConfirm() {
    if (!selectedSlot) return;
    setSubmitting(true);
    setSubmitError("");
    try {
      await onReschedule(appointment.id, {
        doctor_id: doctorId.trim(),
        start_at: selectedSlot.start_at,
        end_at: selectedSlot.end_at,
      });
      onClose();
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Unable to reschedule this appointment."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title="Reschedule appointment"
      description={`Current visit: ${formatDateTime(appointment.start_at)} (IST)`}
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Keep current
          </Button>
          <Button
            variant="primary"
            onClick={() => void handleConfirm()}
            loading={submitting}
            disabled={!selectedSlot}
          >
            Confirm reschedule
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <div className="space-y-1.5">
          <label
            htmlFor="resched-doctor"
            className="block text-xs font-medium text-slate-700"
          >
            Doctor UUID
          </label>
          <Input
            id="resched-doctor"
            value={doctorId}
            onChange={(e) => {
              setDoctorId(e.target.value);
              setSelectedSlot(null);
            }}
            className="font-mono text-xs"
          />
        </div>

        <div className="flex items-end gap-2">
          <div className="flex-1 space-y-1.5">
            <label
              htmlFor="resched-date"
              className="block text-xs font-medium text-slate-700"
            >
              New date
            </label>
            <div className="relative">
              <Calendar className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <Input
                id="resched-date"
                type="date"
                value={date}
                onChange={(e) => {
                  setDate(e.target.value);
                  setSelectedSlot(null);
                }}
                className="pl-8"
              />
            </div>
          </div>
          <Button
            variant="secondary"
            loading={loading}
            onClick={() => {
              setSelectedSlot(null);
              void fetchSlots(doctorId, date);
            }}
          >
            <Search className="h-3.5 w-3.5" />
            Check slots
          </Button>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        <SlotPicker
          slots={slots}
          loading={loading}
          searched={searched}
          selectedSlot={selectedSlot}
          onSelect={setSelectedSlot}
        />

        {selectedSlot && (
          <Alert variant="info" title="New selected time">
            {formatDateTime(selectedSlot.start_at)} (IST)
          </Alert>
        )}

        {submitError && <Alert variant="error">{submitError}</Alert>}
      </div>
    </Dialog>
  );
}

export function RescheduleModal({
  appointment,
  onClose,
  onReschedule,
}: {
  appointment: AppointmentResponse | null;
  onClose: () => void;
  onReschedule: (
    appointmentId: string,
    payload: AppointmentCreateRequest
  ) => Promise<unknown>;
}) {
  if (!appointment) return null;
  return (
    <RescheduleModalBody
      key={appointment.id}
      appointment={appointment}
      onClose={onClose}
      onReschedule={onReschedule}
    />
  );
}
