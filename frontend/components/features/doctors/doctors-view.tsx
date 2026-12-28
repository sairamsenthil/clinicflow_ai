"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  BookmarkPlus,
  Calendar,
  Search,
  Sparkles,
  Stethoscope,
  Trash2,
} from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { useAvailability } from "@/hooks/use-availability";
import { useSavedDoctors } from "@/hooks/use-saved-doctors";
import { useToast } from "@/components/ui/toast";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { SlotPicker } from "@/components/features/doctors/slot-picker";
import { SPECIALISATION_DISCOVERY_ITEMS } from "@/lib/constants";
import { getTodayDateInputValue, shortId } from "@/lib/format";
import { isValidUuid } from "@/lib/utils";
import type { AvailabilitySlotResponse } from "@/lib/types";

export function DoctorsView() {
  const { user } = useAuth();
  const { toast } = useToast();
  const { doctors, upsertDoctor, removeDoctor } = useSavedDoctors(
    user?.clinic_id
  );
  const { slots, loading, error, searched, fetchSlots, reset } =
    useAvailability();

  const [doctorSearchQuery, setDoctorSearchQuery] = useState("");
  const [doctorId, setDoctorId] = useState("");
  const [date, setDate] = useState("");
  const [selectedSlot, setSelectedSlot] =
    useState<AvailabilitySlotResponse | null>(null);

  const [saveLabel, setSaveLabel] = useState("");
  const [saveSpec, setSaveSpec] = useState("");
  const [saveId, setSaveId] = useState("");

  useEffect(() => {
    const id = window.requestAnimationFrame(() =>
      setDate(getTodayDateInputValue())
    );
    return () => window.cancelAnimationFrame(id);
  }, []);

  function handleSaveDoctor(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!saveLabel.trim() || !isValidUuid(saveId)) {
      toast({
        title: "Invalid doctor entry",
        description: "Provide a doctor name and a valid Doctor UUID.",
        variant: "error",
      });
      return;
    }
    upsertDoctor({
      id: saveId.trim(),
      label: saveLabel.trim(),
      specialisation: saveSpec.trim() || undefined,
    });
    setSaveLabel("");
    setSaveSpec("");
    setSaveId("");
    toast({
      title: "Doctor saved locally",
      description: "Quick-select enabled for availability checks and bookings.",
      variant: "success",
    });
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-5 lg:p-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-slate-900">
            Find doctors &amp; check availability
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Discover active specialists through the AI Receptionist or check
            real-time open slots using a Doctor ID.
          </p>
        </div>
        <Link href="/assistant?prompt=Which%20doctors%20are%20available%20at%20SmileCare%20Dental%20Clinic%3F">
          <Button size="sm" variant="primary">
            <Sparkles className="h-3.5 w-3.5" />
            Ask AI to list doctors
          </Button>
        </Link>
      </div>

      <Alert variant="info" title="Live backend mode">
        Doctor directory search currently runs through the AI Receptionist API.
        No fabricated placeholder doctors are shown — every slot check below
        queries your live PostgreSQL availability endpoint.
      </Alert>

      {/* AI-assisted specialist search bar */}
      <Card>
        <CardContent className="p-4">
          <form
            action="/assistant"
            className="flex flex-col gap-2.5 sm:flex-row sm:items-center"
          >
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Input
                name="prompt"
                value={doctorSearchQuery}
                onChange={(e) => setDoctorSearchQuery(e.target.value)}
                placeholder="Search by specialisation or doctor name (e.g. Find an Orthodontist)"
                className="h-10 pl-9"
              />
            </div>
            <Button type="submit" size="lg">
              <Sparkles className="h-4 w-4" />
              Search via AI
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Practo-style specialisation discovery cards */}
      <div className="space-y-3">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
          Browse by dental specialisation
        </h3>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {SPECIALISATION_DISCOVERY_ITEMS.map((item) => (
            <Link
              key={item.id}
              href={`/assistant?prompt=${encodeURIComponent(item.prompt)}`}
              className="group flex flex-col justify-between rounded-xl border border-slate-200/90 bg-white p-4 shadow-xs transition-all duration-150 hover:border-teal-300 hover:bg-teal-50/30"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-50 text-teal-700">
                    <Stethoscope className="h-4 w-4" />
                  </div>
                  <ArrowUpRight className="h-4 w-4 text-slate-300 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-teal-700" />
                </div>
                <p className="mt-3 text-sm font-semibold text-slate-900 group-hover:text-teal-800">
                  {item.name}
                </p>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  {item.summary}
                </p>
              </div>
              <span className="mt-3 text-[11px] font-medium text-teal-700">
                Ask AI Receptionist →
              </span>
            </Link>
          ))}
        </div>
      </div>

      {/* Live availability lookup + saved doctors */}
      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3">
          <CardHeader>
            <CardTitle>Live availability lookup</CardTitle>
            <CardDescription>
              Calls <code className="font-mono text-[11px]">GET /api/v1/appointments/availability</code> directly.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label
                  htmlFor="lookup-doctor-id"
                  className="block text-xs font-medium text-slate-700"
                >
                  Doctor UUID
                </label>
                <Input
                  id="lookup-doctor-id"
                  value={doctorId}
                  onChange={(e) => {
                    setDoctorId(e.target.value);
                    setSelectedSlot(null);
                  }}
                  placeholder="Paste Doctor UUID"
                  className="font-mono text-xs"
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="lookup-date"
                  className="block text-xs font-medium text-slate-700"
                >
                  Date
                </label>
                <div className="relative">
                  <Calendar className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                  <Input
                    id="lookup-date"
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
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                loading={loading}
                onClick={() => {
                  setSelectedSlot(null);
                  void fetchSlots(doctorId, date);
                }}
              >
                <Search className="h-3.5 w-3.5" />
                Check available slots
              </Button>
              {isValidUuid(doctorId) && (
                <Link
                  href={`/appointments?book=1&doctor=${encodeURIComponent(doctorId.trim())}`}
                >
                  <Button variant="primary">Book with this doctor</Button>
                </Link>
              )}
            </div>

            {error && <Alert variant="error">{error}</Alert>}

            <SlotPicker
              slots={slots}
              loading={loading}
              searched={searched}
              selectedSlot={selectedSlot}
              onSelect={setSelectedSlot}
            />
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Saved doctor bookmarks</CardTitle>
            <CardDescription>
              Save Doctor UUIDs locally so names display across your dashboard
              and appointments.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleSaveDoctor} className="space-y-2.5">
              <Input
                value={saveLabel}
                onChange={(e) => setSaveLabel(e.target.value)}
                placeholder="Display name (e.g. Dr. Mehta)"
              />
              <Input
                value={saveSpec}
                onChange={(e) => setSaveSpec(e.target.value)}
                placeholder="Specialisation (optional)"
              />
              <Input
                value={saveId}
                onChange={(e) => setSaveId(e.target.value)}
                placeholder="Doctor UUID"
                className="font-mono text-xs"
              />
              <Button type="submit" size="sm" variant="secondary" className="w-full">
                <BookmarkPlus className="h-3.5 w-3.5" />
                Save bookmark
              </Button>
            </form>

            {doctors.length > 0 && (
              <div className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                {doctors.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between gap-2 px-3 py-2.5"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setDoctorId(doc.id);
                        setSelectedSlot(null);
                        reset();
                      }}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate text-xs font-medium text-slate-900 hover:text-teal-700">
                        {doc.label}
                      </p>
                      <div className="mt-0.5 flex items-center gap-1.5">
                        {doc.specialisation && (
                          <Badge variant="brand" className="px-1.5 py-0 text-[10px]">
                            {doc.specialisation}
                          </Badge>
                        )}
                        <span className="font-mono text-[10px] text-slate-400">
                          {shortId(doc.id)}
                        </span>
                      </div>
                    </button>
                    <button
                      type="button"
                      onClick={() => removeDoctor(doc.id)}
                      aria-label="Remove saved doctor"
                      className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
