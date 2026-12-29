"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Calendar,
  CalendarCheck2,
  Clock,
  RefreshCw,
  Stethoscope,
} from "lucide-react";
import { createAppointment, getDoctorAvailability } from "@/lib/api/appointments";
import { ApiError } from "@/lib/api/client";
import type {
  AppointmentResponse,
  AvailabilitySlotResponse,
  DoctorResponse,
} from "@/lib/types";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Avatar } from "@/components/ui/avatar";
import { SlotPicker } from "@/components/features/doctors/slot-picker";
import {
  formatDate,
  formatTimeRange,
  getTodayDateInputValue,
} from "@/lib/format";
import { createClientId } from "@/lib/utils";

function DoctorBookingDialogBody({
  doctor,
  onClose,
  onBooked,
}: {
  doctor: DoctorResponse;
  onClose: () => void;
  onBooked: (appointment: AppointmentResponse) => void;
}) {
  const [date, setDate] = useState(() => getTodayDateInputValue());
  const [slots, setSlots] = useState<AvailabilitySlotResponse[]>([]);
  const [loadingSlots, setLoadingSlots] = useState(true);
  const [slotsError, setSlotsError] = useState("");
  const [searched, setSearched] = useState(false);
  const [selectedSlot, setSelectedSlot] =
    useState<AvailabilitySlotResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [confirmedAppointment, setConfirmedAppointment] =
    useState<AppointmentResponse | null>(null);
  const [idempotencyKey] = useState(() => createClientId());
  const [reloadTick, setReloadTick] = useState(0);

  // Automatically fetch live slots when opened or when date changes.
  useEffect(() => {
    if (!date || confirmedAppointment) return;
    let active = true;

    getDoctorAvailability(doctor.doctor_id, date)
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
            : "Unable to load available slots for this date."
        );
      })
      .finally(() => {
        if (active) setLoadingSlots(false);
      });

    return () => {
      active = false;
    };
  }, [doctor.doctor_id, date, reloadTick, confirmedAppointment]);

  function handleDateChange(nextDate: string) {
    setDate(nextDate);
    setSelectedSlot(null);
    setSubmitError("");
    setSlotsError("");
    setSearched(false);
    setLoadingSlots(Boolean(nextDate));
  }

  function handleRefreshSlots() {
    setSelectedSlot(null);
    setSubmitError("");
    setSlotsError("");
    setSearched(false);
    setLoadingSlots(true);
    setReloadTick((tick) => tick + 1);
  }

  async function handleConfirmBooking() {
    if (!selectedSlot) {
      setSubmitError("Please choose an available time slot.");
      return;
    }

    setSubmitting(true);
    setSubmitError("");
    try {
      const created = await createAppointment(
        {
          doctor_id: doctor.doctor_id,
          start_at: selectedSlot.start_at,
          end_at: selectedSlot.end_at,
        },
        idempotencyKey
      );
      setConfirmedAppointment(created);
      onBooked(created);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err.detail
          : "Unable to complete your booking. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (confirmedAppointment) {
    return (
      <Dialog
        open
        onClose={onClose}
        title="Appointment confirmed"
        description="Your visit has been booked directly with the clinic."
        maxWidthClassName="max-w-md"
        footer={
          <>
            <Button variant="secondary" onClick={onClose}>
              Done
            </Button>
            <Link href="/appointments">
              <Button variant="primary">View appointments</Button>
            </Link>
          </>
        }
      >
        <div className="space-y-4">
          <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
            <CalendarCheck2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
            <div className="min-w-0 space-y-1 text-xs">
              <p className="text-sm font-semibold text-emerald-950">
                {doctor.doctor_name}
              </p>
              {doctor.specialisation && (
                <p className="text-emerald-800">{doctor.specialisation}</p>
              )}
              <p className="font-medium text-emerald-900 tabular-nums pt-1">
                {formatDate(confirmedAppointment.start_at)} ·{" "}
                {formatTimeRange(
                  confirmedAppointment.start_at,
                  confirmedAppointment.end_at
                )}{" "}
                (IST)
              </p>
            </div>
          </div>

          <dl className="grid gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <dt className="text-slate-500">Status</dt>
              <dd className="font-medium capitalize text-emerald-700">
                {confirmedAppointment.status}
              </dd>
            </div>
            <div className="flex flex-col gap-0.5">
              <dt className="text-slate-500">Appointment ID</dt>
              <dd className="break-all font-mono text-[11px] text-slate-800">
                {confirmedAppointment.id}
              </dd>
            </div>
          </dl>
        </div>
      </Dialog>
    );
  }

  return (
    <Dialog
      open
      onClose={onClose}
      title="Book appointment"
      description="Select a date and available time slot to confirm immediately."
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={() => void handleConfirmBooking()}
            loading={submitting}
            disabled={!selectedSlot || loadingSlots}
          >
            Confirm &amp; book
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {/* Selected doctor summary */}
        <div className="flex items-center gap-3 rounded-xl border border-slate-200/90 bg-slate-50/70 p-3.5">
          <Avatar name={doctor.doctor_name} size="md" />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">
              {doctor.doctor_name}
            </p>
            <div className="mt-1 flex flex-wrap items-center gap-1.5">
              {doctor.specialisation && (
                <Badge variant="brand">{doctor.specialisation}</Badge>
              )}
              <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                <Clock className="h-3 w-3" />
                {doctor.appointment_duration_minutes} min
              </span>
            </div>
            {doctor.qualification && (
              <p className="mt-1 truncate text-[11px] text-slate-500">
                {doctor.qualification}
              </p>
            )}
          </div>
        </div>

        {/* Date selector */}
        <div className="flex items-end gap-2">
          <div className="flex-1 space-y-1.5">
            <label
              htmlFor="doctor-book-date"
              className="block text-xs font-medium text-slate-700"
            >
              Appointment date
            </label>
            <div className="relative">
              <Calendar className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <Input
                id="doctor-book-date"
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
            onClick={handleRefreshSlots}
            disabled={loadingSlots}
            title="Refresh available slots"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loadingSlots ? "animate-spin" : ""}`}
            />
            Refresh
          </Button>
        </div>

        {/* Time slots */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-700">
              Available time slots <span className="text-slate-400">(IST)</span>
            </span>
            {searched && !loadingSlots && slots.length > 0 && (
              <span className="text-[11px] text-slate-500 tabular-nums">
                {slots.length} open
              </span>
            )}
          </div>

          {slotsError && <Alert variant="error">{slotsError}</Alert>}

          <SlotPicker
            slots={slots}
            loading={loadingSlots}
            searched={searched}
            selectedSlot={selectedSlot}
            onSelect={(slot) => {
              setSelectedSlot(slot);
              setSubmitError("");
            }}
          />
        </div>

        {selectedSlot && (
          <Alert variant="info" title="Selected slot">
            <span className="inline-flex items-center gap-1.5 font-medium tabular-nums">
              <Stethoscope className="h-3.5 w-3.5" />
              {formatDate(selectedSlot.start_at)} ·{" "}
              {formatTimeRange(selectedSlot.start_at, selectedSlot.end_at)} (IST)
            </span>
          </Alert>
        )}

        {submitError && <Alert variant="error">{submitError}</Alert>}
      </div>
    </Dialog>
  );
}

export function DoctorBookingDialog({
  doctor,
  onClose,
  onBooked,
}: {
  doctor: DoctorResponse | null;
  onClose: () => void;
  onBooked: (appointment: AppointmentResponse) => void;
}) {
  if (!doctor) return null;
  return (
    <DoctorBookingDialogBody
      key={doctor.doctor_id}
      doctor={doctor}
      onClose={onClose}
      onBooked={onBooked}
    />
  );
}
