"use client";

import { useState } from "react";
import { Calendar, Search } from "lucide-react";
import type {
  AppointmentCreateRequest,
  AvailabilitySlotResponse,
  SavedDoctorDirectoryEntry,
} from "@/lib/types";
import { useAvailability } from "@/hooks/use-availability";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { SlotPicker } from "@/components/features/doctors/slot-picker";
import { formatDateTime, getTodayDateInputValue } from "@/lib/format";
import { createClientId } from "@/lib/utils";

function BookingModalBody({
  onClose,
  onBook,
  savedDoctors,
  defaultDoctorId,
}: {
  onClose: () => void;
  onBook: (
    payload: AppointmentCreateRequest,
    idempotencyKey: string
  ) => Promise<unknown>;
  savedDoctors: SavedDoctorDirectoryEntry[];
  defaultDoctorId: string;
}) {
  const [doctorId, setDoctorId] = useState(defaultDoctorId);
  const [date, setDate] = useState(() => getTodayDateInputValue());
  const [selectedSlot, setSelectedSlot] =
    useState<AvailabilitySlotResponse | null>(null);
  const [submitError, setSubmitError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [idempotencyKey] = useState(() => createClientId());

  const { slots, loading, error, searched, fetchSlots, reset } =
    useAvailability();

  async function handleCheckSlots() {
    setSelectedSlot(null);
    setSubmitError("");
    await fetchSlots(doctorId, date);
  }

  async function handleConfirmBooking() {
    if (!selectedSlot) {
      setSubmitError("Please select an available time slot.");
      return;
    }
    setSubmitting(true);
    setSubmitError("");
    try {
      await onBook(
        {
          doctor_id: doctorId.trim(),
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
      description="Check live availability and reserve a slot with idempotency protection."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={() => void handleConfirmBooking()}
            loading={submitting}
            disabled={!selectedSlot}
          >
            Confirm booking
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {savedDoctors.length > 0 && (
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-slate-700">
              Saved doctors
            </label>
            <div className="flex flex-wrap gap-1.5">
              {savedDoctors.map((doc) => (
                <button
                  key={doc.id}
                  type="button"
                  onClick={() => {
                    setDoctorId(doc.id);
                    setSelectedSlot(null);
                    reset();
                  }}
                  className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                    doctorId === doc.id
                      ? "border-teal-600 bg-teal-50 text-teal-800"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {doc.label}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="space-y-1.5">
          <label
            htmlFor="booking-doctor-id"
            className="block text-xs font-medium text-slate-700"
          >
            Doctor UUID
          </label>
          <Input
            id="booking-doctor-id"
            value={doctorId}
            onChange={(e) => {
              setDoctorId(e.target.value);
              setSelectedSlot(null);
            }}
            placeholder="e.g. 0f4c2b8a-..."
            className="font-mono text-xs"
          />
          <p className="text-[11px] text-slate-400">
            Not sure of the ID? Use the AI Receptionist or save doctor IDs in
            the Doctors directory.
          </p>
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
            onClick={() => void handleCheckSlots()}
            loading={loading}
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
          <Alert variant="info" title="Selected slot">
            {formatDateTime(selectedSlot.start_at)} (IST)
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
  savedDoctors,
  defaultDoctorId = "",
}: {
  open: boolean;
  onClose: () => void;
  onBook: (
    payload: AppointmentCreateRequest,
    idempotencyKey: string
  ) => Promise<unknown>;
  savedDoctors: SavedDoctorDirectoryEntry[];
  defaultDoctorId?: string;
}) {
  if (!open) return null;
  return (
    <BookingModalBody
      key={defaultDoctorId || "new"}
      onClose={onClose}
      onBook={onBook}
      savedDoctors={savedDoctors}
      defaultDoctorId={defaultDoctorId}
    />
  );
}
