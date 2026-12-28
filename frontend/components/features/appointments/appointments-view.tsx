"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  CalendarDays,
  CalendarPlus,
  RefreshCw,
  Stethoscope,
  Clock,
  Timer,
  FileText,
  CalendarClock,
  XCircle,
} from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { useAppointments } from "@/hooks/use-appointments";
import { useSavedDoctors } from "@/hooks/use-saved-doctors";
import { useToast } from "@/components/ui/toast";
import { Tabs } from "@/components/ui/tabs";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { AppointmentStatusBadge } from "@/components/features/appointments/appointment-status-badge";
import { BookingModal } from "@/components/features/appointments/booking-modal";
import { RescheduleModal } from "@/components/features/appointments/reschedule-modal";
import { CancelModal } from "@/components/features/appointments/cancel-modal";
import type { AppointmentResponse } from "@/lib/types";

import {
  formatDate,
  formatTimeRange,
  getDurationMinutes,
  shortId,
} from "@/lib/format";

type FilterTab = "upcoming" | "past" | "cancelled";

export function AppointmentsView() {
  const { user } = useAuth();
  const { toast } = useToast();
  const router = useRouter();
  const searchParams = useSearchParams();
  const isPatient = user?.role === "patient";

  const { appointments, loading, error, refresh, book, cancel, reschedule } =
    useAppointments(isPatient);
  const { doctors: savedDoctors, getDoctorLabel } = useSavedDoctors(
    user?.clinic_id,
  );

  const [tab, setTab] = useState<FilterTab>("upcoming");
  const [bookingOpen, setBookingOpen] = useState(false);
  const [defaultDoctorId, setDefaultDoctorId] = useState("");
  const [rescheduleTarget, setRescheduleTarget] =
    useState<AppointmentResponse | null>(null);
  const [cancelTarget, setCancelTarget] = useState<AppointmentResponse | null>(
    null,
  );
  const [nowMs, setNowMs] = useState<number | null>(null);

  useEffect(() => {
    const id = window.requestAnimationFrame(() => setNowMs(Date.now()));
    return () => window.cancelAnimationFrame(id);
  }, []);

  useEffect(() => {
    const shouldBook = searchParams.get("book") === "1";
    const doc = searchParams.get("doctor") ?? "";
    if (!shouldBook) return;
    const id = window.requestAnimationFrame(() => {
      setDefaultDoctorId(doc);
      setBookingOpen(true);
      router.replace("/appointments");
    });
    return () => window.cancelAnimationFrame(id);
  }, [searchParams, router]);

  const grouped = useMemo(() => {
    const cutoff = nowMs ?? 0;
    const upcoming: AppointmentResponse[] = [];
    const past: AppointmentResponse[] = [];
    const cancelled: AppointmentResponse[] = [];

    for (const appt of appointments) {
      const startMs = new Date(appt.start_at).getTime();
      if (appt.status === "cancelled") {
        cancelled.push(appt);
      } else if (
        (appt.status === "confirmed" || appt.status === "pending") &&
        startMs > cutoff
      ) {
        upcoming.push(appt);
      } else {
        past.push(appt);
      }
    }

    upcoming.sort(
      (a, b) => new Date(a.start_at).getTime() - new Date(b.start_at).getTime(),
    );
    return { upcoming, past, cancelled };
  }, [appointments, nowMs]);

  const activeList = grouped[tab];

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-5 lg:p-6">
      {/* Header row */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-slate-900">
            Appointments
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            View, book, reschedule, or cancel visits in real time.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={() => void refresh()}
            disabled={loading}
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            />
            Refresh
          </Button>
          <Button
            size="sm"
            variant="primary"
            disabled={!isPatient}
            onClick={() => {
              setDefaultDoctorId("");
              setBookingOpen(true);
            }}
          >
            <CalendarPlus className="h-3.5 w-3.5" />
            Book appointment
          </Button>
        </div>
      </div>

      {!isPatient && user && (
        <Alert variant="warning" title="Patient access required">
          Appointments endpoints currently allow patient accounts only.
        </Alert>
      )}

      {error && <Alert variant="error">{error}</Alert>}

      <Tabs
        value={tab}
        onChange={setTab}
        options={[
          {
            value: "upcoming",
            label: "Upcoming",
            count: grouped.upcoming.length,
          },
          { value: "past", label: "Past", count: grouped.past.length },
          {
            value: "cancelled",
            label: "Cancelled",
            count: grouped.cancelled.length,
          },
        ]}
      />

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-20 w-full rounded-xl" />
          <Skeleton className="h-20 w-full rounded-xl" />
          <Skeleton className="h-20 w-full rounded-xl" />
        </div>
      ) : activeList.length === 0 ? (
        <EmptyState
          icon={<CalendarDays className="h-5 w-5" />}
          title={
            tab === "upcoming"
              ? "No upcoming appointments"
              : tab === "past"
                ? "No past visits yet"
                : "No cancelled appointments"
          }
          description={
            tab === "upcoming"
              ? "Schedule a new slot directly or chat with ClinicFlow AI to find the right dentist."
              : "Completed or updated visits will appear here automatically."
          }
          action={
            tab === "upcoming" && isPatient ? (
              <Button size="sm" onClick={() => setBookingOpen(true)}>
                Book appointment
              </Button>
            ) : undefined
          }
        />
      ) : (
        <Card className="overflow-hidden border border-slate-200 shadow-sm">
          <div className="divide-y divide-slate-100">
            {activeList.map((appt) => {
              const duration = getDurationMinutes(appt.start_at, appt.end_at);
              const canModify =
                tab === "upcoming" &&
                (appt.status === "pending" || appt.status === "confirmed");

              return (
                <article
                  key={appt.id}
                  className="group bg-white transition-all duration-200 hover:bg-slate-50/40"
                >
                  {/* Appointment header */}
                  <div className="flex flex-col gap-4 border-b border-slate-100 bg-gradient-to-r from-teal-50/70 via-white to-white p-5 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex min-w-0 items-center gap-3">
                      <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-teal-100 text-teal-700">
                        <Stethoscope className="h-6 w-6" />
                      </div>

                      <div className="min-w-0">
                        <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                          Dental appointment
                        </p>
                        <h3 className="mt-1 whitespace-normal break-words text-lg font-bold text-slate-900">
                          {appt.doctor_name || "Doctor details unavailable"}
                        </h3>

                        <p className="text-sm text-slate-500">
                          {appt.specialisation_name ||
                            "Specialisation unavailable"}
                          {appt.doctor_qualification
                            ? ` · ${appt.doctor_qualification}`
                            : ""}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-3">
                      <AppointmentStatusBadge status={appt.status} />
                      <span className="rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs font-medium text-slate-700 break-all">
                        Appointment ID: {appt.id}
                      </span>
                    </div>
                  </div>

                  {/* Appointment information */}
                  <div className="grid gap-5 p-5 sm:grid-cols-2 lg:grid-cols-3">
                    {/* Date */}
                    <div className="flex items-start gap-3">
                      <div className="rounded-lg bg-blue-50 p-2.5 text-blue-600">
                        <CalendarDays className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                          Appointment date
                        </p>
                        <p className="mt-1 text-sm font-semibold text-slate-800">
                          {formatDate(appt.start_at)}
                        </p>
                      </div>
                    </div>

                    {/* Time */}
                    <div className="flex items-start gap-3">
                      <div className="rounded-lg bg-violet-50 p-2.5 text-violet-600">
                        <Clock className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                          Appointment time
                        </p>
                        <p className="mt-1 text-sm font-semibold text-slate-800">
                          {formatTimeRange(appt.start_at, appt.end_at)}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          India Standard Time (IST)
                        </p>
                      </div>
                    </div>

                    {/* Duration */}
                    <div className="flex items-start gap-3">
                      <div className="rounded-lg bg-amber-50 p-2.5 text-amber-600">
                        <Timer className="h-5 w-5" />
                      </div>
                      <div>
                        <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                          Duration
                        </p>
                        <p className="mt-1 text-sm font-semibold text-slate-800">
                          {duration > 0
                            ? `${duration} minutes`
                            : "Not available"}
                        </p>
                      </div>
                    </div>

                    {/* Appointment reference */}
                    <div className="flex items-start gap-3 sm:col-span-2 lg:col-span-3">
                      <div className="rounded-lg bg-slate-100 p-2.5 text-slate-600">
                        <FileText className="h-5 w-5" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
                          Appointment reference ID
                        </p>
                        <p className="mt-1 break-all font-mono text-xs font-medium text-slate-700">
                          {appt.id}
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Footer actions */}
                  <div className="flex flex-col gap-3 border-t border-slate-100 bg-slate-50/70 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
                    <p className="text-xs text-slate-500">
                      {canModify
                        ? "Manage your upcoming appointment"
                        : "Appointment record"}
                    </p>

                    {canModify && (
                      <div className="flex flex-wrap items-center gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          className="gap-2"
                          onClick={() => setRescheduleTarget(appt)}
                        >
                          <CalendarClock className="h-4 w-4" />
                          Reschedule
                        </Button>

                        <Button
                          size="sm"
                          variant="ghost"
                          className="gap-2 text-rose-600 hover:bg-rose-50 hover:text-rose-700"
                          onClick={() => setCancelTarget(appt)}
                        >
                          <XCircle className="h-4 w-4" />
                          Cancel appointment
                        </Button>
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </Card>
      )}

      <BookingModal
        open={bookingOpen}
        onClose={() => setBookingOpen(false)}
        savedDoctors={savedDoctors}
        defaultDoctorId={defaultDoctorId}
        onBook={async (payload, key) => {
          await book(payload, key);
          toast({
            title: "Appointment booked",
            description: "Your visit is confirmed on your schedule.",
            variant: "success",
          });
          setTab("upcoming");
        }}
      />

      <RescheduleModal
        appointment={rescheduleTarget}
        onClose={() => setRescheduleTarget(null)}
        onReschedule={async (id, payload) => {
          await reschedule(id, payload);
          toast({
            title: "Appointment rescheduled",
            description: "Your new time slot has been saved.",
            variant: "success",
          });
        }}
      />

      <CancelModal
        appointment={cancelTarget}
        doctorLabel={cancelTarget ? getDoctorLabel(cancelTarget.doctor_id) : ""}
        onClose={() => setCancelTarget(null)}
        onCancel={async (id) => {
          await cancel(id);
          toast({
            title: "Appointment cancelled",
            description: "The slot has been released.",
            variant: "info",
          });
        }}
      />
    </div>
  );
}
