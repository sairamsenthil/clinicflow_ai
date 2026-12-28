"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  CalendarCheck2,
  CalendarPlus,
  Clock,
  MessageSquare,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { useAppointments } from "@/hooks/use-appointments";
import { useChatThreads } from "@/hooks/use-chat-threads";
import { useSavedDoctors } from "@/hooks/use-saved-doctors";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Alert } from "@/components/ui/alert";
import { AppointmentStatusBadge } from "@/components/features/appointments/appointment-status-badge";
import { CLINIC_NAME } from "@/lib/constants";
import {
  formatDate,
  formatShortDate,
  formatTimeRange,
} from "@/lib/format";

export function DashboardView() {
  const { user } = useAuth();
  const isPatient = user?.role === "patient";
  const { appointments, loading, error } = useAppointments(isPatient);
  const { threads } = useChatThreads(user?.clinic_id, user?.id);
  const { getDoctorLabel } = useSavedDoctors(user?.clinic_id);

  // Capture current time after mount to stay compliant with Next.js 16 Cache Components.
  const [nowMs, setNowMs] = useState<number | null>(null);
  useEffect(() => {
    const id = window.requestAnimationFrame(() => setNowMs(Date.now()));
    return () => window.cancelAnimationFrame(id);
  }, []);

  const metrics = useMemo(() => {
    const cutoff = nowMs ?? 0;
    const upcoming = appointments
      .filter(
        (a) =>
          (a.status === "confirmed" || a.status === "pending") &&
          new Date(a.start_at).getTime() > cutoff
      )
      .sort(
        (a, b) =>
          new Date(a.start_at).getTime() - new Date(b.start_at).getTime()
      );
    const confirmedCount = appointments.filter(
      (a) => a.status === "confirmed"
    ).length;
    const cancelledCount = appointments.filter(
      (a) => a.status === "cancelled"
    ).length;

    return {
      upcoming,
      nextAppointment: upcoming[0] ?? null,
      confirmedCount,
      cancelledCount,
      totalCount: appointments.length,
    };
  }, [appointments, nowMs]);

  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "there";

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-5 lg:p-6">
      {/* Greeting header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-slate-900">
            Good to see you, {firstName}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Here is your latest activity at {CLINIC_NAME}.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link href="/appointments?book=1">
            <Button size="sm" variant="secondary">
              <CalendarPlus className="h-3.5 w-3.5" />
              Book visit
            </Button>
          </Link>
          <Link href="/assistant">
            <Button size="sm" variant="primary">
              <Sparkles className="h-3.5 w-3.5" />
              Open AI Receptionist
            </Button>
          </Link>
        </div>
      </div>

      {!isPatient && user && (
        <Alert variant="warning" title="Patient portal view">
          Signed in with role <strong>{user.role}</strong>. Appointment
          endpoints currently require a patient account.
        </Alert>
      )}

      {error && <Alert variant="error">{error}</Alert>}

      {/* Stripe-style KPI grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Upcoming visits
              </p>
              <Clock className="h-4 w-4 text-teal-600" />
            </div>
            {loading ? (
              <Skeleton className="mt-2 h-8 w-12" />
            ) : (
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-slate-900">
                {metrics.upcoming.length}
              </p>
            )}
            <p className="mt-1 text-[11px] text-slate-500">
              Pending &amp; confirmed future slots
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Confirmed
              </p>
              <CalendarCheck2 className="h-4 w-4 text-emerald-600" />
            </div>
            {loading ? (
              <Skeleton className="mt-2 h-8 w-12" />
            ) : (
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-slate-900">
                {metrics.confirmedCount}
              </p>
            )}
            <p className="mt-1 text-[11px] text-slate-500">
              Active confirmed bookings
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                Total history
              </p>
              <Stethoscope className="h-4 w-4 text-slate-400" />
            </div>
            {loading ? (
              <Skeleton className="mt-2 h-8 w-12" />
            ) : (
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-slate-900">
                {metrics.totalCount}
              </p>
            )}
            <p className="mt-1 text-[11px] text-slate-500">
              {metrics.cancelledCount} cancelled
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                AI threads
              </p>
              <MessageSquare className="h-4 w-4 text-teal-600" />
            </div>
            <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-slate-900">
              {threads.length}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              Saved checkpoint conversations
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main two-column split */}
      <div className="grid gap-5 lg:grid-cols-3">
        {/* Next Appointment + Upcoming */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Next appointment</CardTitle>
              <p className="mt-0.5 text-xs text-slate-500">
                Your closest upcoming visit at {CLINIC_NAME}
              </p>
            </div>
            <Link
              href="/appointments"
              className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-800"
            >
              View all
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </CardHeader>
          <CardContent>
            {loading ? (
              <div className="space-y-3">
                <Skeleton className="h-20 w-full rounded-xl" />
                <Skeleton className="h-12 w-full rounded-lg" />
              </div>
            ) : metrics.nextAppointment ? (
              <div className="space-y-4">
                <div className="flex flex-col justify-between gap-4 rounded-xl border border-teal-200/80 bg-teal-50/40 p-4 sm:flex-row sm:items-center">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">
                        {getDoctorLabel(metrics.nextAppointment.doctor_id)}
                      </span>
                      <AppointmentStatusBadge
                        status={metrics.nextAppointment.status}
                      />
                    </div>
                    <p className="mt-1.5 text-xs text-slate-700 tabular-nums">
                      {formatDate(metrics.nextAppointment.start_at)} ·{" "}
                      {formatTimeRange(
                        metrics.nextAppointment.start_at,
                        metrics.nextAppointment.end_at
                      )}{" "}
                      (IST)
                    </p>
                  </div>
                  <Link href="/appointments">
                    <Button size="sm" variant="secondary">
                      Manage visit
                    </Button>
                  </Link>
                </div>

                {metrics.upcoming.slice(1, 4).length > 0 && (
                  <div className="divide-y divide-slate-100 rounded-xl border border-slate-200/80">
                    {metrics.upcoming.slice(1, 4).map((appt) => (
                      <div
                        key={appt.id}
                        className="flex items-center justify-between gap-3 px-4 py-3 text-xs"
                      >
                        <div className="min-w-0">
                          <p className="truncate font-medium text-slate-900">
                            {getDoctorLabel(appt.doctor_id)}
                          </p>
                          <p className="mt-0.5 text-slate-500 tabular-nums">
                            {formatShortDate(appt.start_at)} ·{" "}
                            {formatTimeRange(appt.start_at, appt.end_at)}
                          </p>
                        </div>
                        <AppointmentStatusBadge status={appt.status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <EmptyState
                icon={<CalendarCheck2 className="h-5 w-5" />}
                title="No upcoming appointments"
                description="Book a checkup directly with a doctor slot or ask the AI Receptionist to help you find a specialist."
                action={
                  <div className="flex flex-wrap justify-center gap-2">
                    <Link href="/appointments?book=1">
                      <Button size="sm" variant="primary">
                        Book appointment
                      </Button>
                    </Link>
                    <Link href="/doctors">
                      <Button size="sm" variant="secondary">
                        Find a doctor
                      </Button>
                    </Link>
                  </div>
                }
              />
            )}
          </CardContent>
        </Card>

        {/* Recent AI Conversations */}
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Recent AI chats</CardTitle>
              <p className="mt-0.5 text-xs text-slate-500">
                Resume any checkpoint thread
              </p>
            </div>
            <Link
              href="/assistant"
              className="text-xs font-medium text-teal-700 hover:text-teal-800"
            >
              Open
            </Link>
          </CardHeader>
          <CardContent className="space-y-2">
            {threads.length === 0 ? (
              <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-4 py-7 text-center">
                <Sparkles className="mx-auto mb-2 h-4 w-4 text-teal-600" />
                <p className="text-xs font-medium text-slate-700">
                  Start your first chat
                </p>
                <p className="mt-1 text-[11px] text-slate-500">
                  Ask about timings, fees, policies, or specialists.
                </p>
                <Link href="/assistant" className="mt-3 inline-block">
                  <Button size="sm" variant="secondary">
                    Say hello
                  </Button>
                </Link>
              </div>
            ) : (
              threads.slice(0, 5).map((thread) => (
                <Link
                  key={thread.conversationId}
                  href={`/assistant?thread=${encodeURIComponent(thread.conversationId)}`}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2.5 transition-colors hover:border-teal-200 hover:bg-teal-50/40"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-slate-800">
                      {thread.title}
                    </p>
                    <p className="mt-0.5 text-[10px] text-slate-400 tabular-nums">
                      {thread.messages.length} msgs ·{" "}
                      {formatShortDate(thread.updatedAt)}
                    </p>
                  </div>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                </Link>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
