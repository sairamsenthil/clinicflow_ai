"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  CalendarPlus,
  Clock,
  GraduationCap,
  RefreshCw,
  Search,
  Sparkles,
  Stethoscope,
  X,
} from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { useDoctors } from "@/hooks/use-doctors";
import { useToast } from "@/components/ui/toast";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Avatar } from "@/components/ui/avatar";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { DoctorBookingDialog } from "@/components/features/doctors/doctor-booking-dialog";
import type { DoctorResponse } from "@/lib/types";
import { cn } from "@/lib/utils";

export function DoctorsView() {
  const { user } = useAuth();
  const { toast } = useToast();
  const isPatient = user?.role === "patient";

  const { doctors, specialisations, loading, error, refresh } = useDoctors(
    Boolean(user)
  );

  const [query, setQuery] = useState("");
  const [selectedSpecialisation, setSelectedSpecialisation] =
    useState<string>("all");
  const [bookingDoctor, setBookingDoctor] = useState<DoctorResponse | null>(
    null
  );

  const filteredDoctors = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return doctors.filter((doctor) => {
      const matchesSpec =
        selectedSpecialisation === "all" ||
        (doctor.specialisation ?? "").toLowerCase() ===
          selectedSpecialisation.toLowerCase();
      if (!matchesSpec) return false;
      if (!normalizedQuery) return true;
      return (
        doctor.doctor_name.toLowerCase().includes(normalizedQuery) ||
        (doctor.specialisation ?? "").toLowerCase().includes(normalizedQuery) ||
        (doctor.qualification ?? "").toLowerCase().includes(normalizedQuery)
      );
    });
  }, [doctors, query, selectedSpecialisation]);

  const hasFilters = Boolean(query.trim()) || selectedSpecialisation !== "all";

  return (
    <div className="mx-auto max-w-6xl space-y-5 p-5 lg:p-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-slate-900">
            Doctors
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Browse active clinic specialists, pick a date and time, and book
            directly.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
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
          <Link href="/assistant">
            <Button size="sm" variant="ghost">
              <Sparkles className="h-3.5 w-3.5 text-teal-700" />
              Need help choosing?
            </Button>
          </Link>
        </div>
      </div>

      {!isPatient && user && (
        <Alert variant="warning" title="Patient access required for booking">
          Signed in with role <strong>{user.role}</strong>. You can browse
          doctors here, but booking requires a patient account.
        </Alert>
      )}

      {error && <Alert variant="error">{error}</Alert>}

      {/* Search + Specialisation filters */}
      <Card>
        <CardContent className="space-y-3.5 p-4">
          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search doctors by name, specialisation, or qualification…"
                className="h-10 pl-9 pr-9"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  aria-label="Clear search"
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
            <span className="text-xs text-slate-500 tabular-nums shrink-0">
              {loading
                ? "Loading…"
                : `${filteredDoctors.length} doctor${filteredDoctors.length === 1 ? "" : "s"}`}
            </span>
          </div>

          {specialisations.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setSelectedSpecialisation("all")}
                className={cn(
                  "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                  selectedSpecialisation === "all"
                    ? "border-teal-700 bg-teal-700 text-white"
                    : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
                )}
              >
                All specialisations
              </button>
              {specialisations.map((spec) => {
                const active =
                  selectedSpecialisation.toLowerCase() ===
                  spec.name.toLowerCase();
                return (
                  <button
                    key={spec.specialisation_id}
                    type="button"
                    onClick={() => setSelectedSpecialisation(spec.name)}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                      active
                        ? "border-teal-700 bg-teal-700 text-white"
                        : "border-slate-200 bg-white text-slate-600 hover:border-teal-300 hover:bg-teal-50/50 hover:text-teal-800"
                    )}
                  >
                    {spec.name}
                  </button>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Doctors list */}
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Skeleton className="h-48 rounded-xl" />
          <Skeleton className="h-48 rounded-xl" />
          <Skeleton className="h-48 rounded-xl" />
        </div>
      ) : filteredDoctors.length === 0 ? (
        <EmptyState
          icon={<Stethoscope className="h-5 w-5" />}
          title={hasFilters ? "No matching doctors found" : "No active doctors"}
          description={
            hasFilters
              ? "Try clearing your search term or selecting a different specialisation."
              : "No active doctors are currently listed for this clinic."
          }
          action={
            hasFilters ? (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setQuery("");
                  setSelectedSpecialisation("all");
                }}
              >
                Clear filters
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredDoctors.map((doctor) => (
            <Card
              key={doctor.doctor_id}
              className="flex flex-col justify-between transition-all duration-150 hover:border-teal-300 hover:shadow-sm"
            >
              <CardContent className="space-y-4 p-5">
                <div className="flex items-start gap-3">
                  <Avatar name={doctor.doctor_name} size="lg" />
                  <div className="min-w-0 flex-1">
                    <h3 className="text-sm font-semibold tracking-tight text-slate-900 leading-snug">
                      {doctor.doctor_name}
                    </h3>
                    {doctor.specialisation && (
                      <Badge variant="brand" className="mt-1.5">
                        {doctor.specialisation}
                      </Badge>
                    )}
                  </div>
                </div>

                <div className="space-y-1.5 border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <div className="flex items-center gap-2">
                    <GraduationCap className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    <span className="truncate">
                      {doctor.qualification || "Qualification not listed"}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Clock className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                    <span className="tabular-nums">
                      {doctor.appointment_duration_minutes} minute consultation
                    </span>
                  </div>
                </div>
              </CardContent>

              <div className="border-t border-slate-100 bg-slate-50/60 px-5 py-3">
                <Button
                  size="sm"
                  variant="primary"
                  className="w-full"
                  disabled={!isPatient}
                  onClick={() => setBookingDoctor(doctor)}
                >
                  <CalendarPlus className="h-3.5 w-3.5" />
                  Book appointment
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <DoctorBookingDialog
        doctor={bookingDoctor}
        onClose={() => setBookingDoctor(null)}
        onBooked={() => {
          toast({
            title: "Appointment booked",
            description: "Your appointment has been confirmed directly.",
            variant: "success",
          });
        }}
      />
    </div>
  );
}
