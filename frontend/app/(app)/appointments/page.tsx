import { Suspense } from "react";
import type { Metadata } from "next";
import { AppointmentsView } from "@/components/features/appointments/appointments-view";
import { Skeleton } from "@/components/ui/skeleton";

export const metadata: Metadata = {
  title: "Appointments",
};

export default function AppointmentsPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl space-y-4 p-6">
          <Skeleton className="h-8 w-44" />
          <Skeleton className="h-48 w-full rounded-xl" />
        </div>
      }
    >
      <AppointmentsView />
    </Suspense>
  );
}
