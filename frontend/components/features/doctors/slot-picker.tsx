"use client";

import { Clock } from "lucide-react";
import type { AvailabilitySlotResponse } from "@/lib/types";
import { formatTimeRange } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";

export function SlotPicker({
  slots,
  loading,
  searched,
  selectedSlot,
  onSelect,
}: {
  slots: AvailabilitySlotResponse[];
  loading: boolean;
  searched: boolean;
  selectedSlot: AvailabilitySlotResponse | null;
  onSelect: (slot: AvailabilitySlotResponse) => void;
}) {
  if (loading) {
    return (
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        <Skeleton className="h-10 rounded-lg" />
        <Skeleton className="h-10 rounded-lg" />
        <Skeleton className="h-10 rounded-lg" />
        <Skeleton className="h-10 rounded-lg" />
        <Skeleton className="h-10 rounded-lg" />
        <Skeleton className="h-10 rounded-lg" />
      </div>
    );
  }

  if (searched && slots.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 px-4 py-6 text-center">
        <Clock className="mx-auto mb-1.5 h-4 w-4 text-slate-400" />
        <p className="text-xs font-medium text-slate-700">
          No open slots for this date
        </p>
        <p className="mt-0.5 text-[11px] text-slate-500">
          Try another date or verify the doctor ID.
        </p>
      </div>
    );
  }

  if (slots.length === 0) {
    return null;
  }

  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
      {slots.map((slot) => {
        const active =
          selectedSlot?.start_at === slot.start_at &&
          selectedSlot?.end_at === slot.end_at;
        return (
          <button
            key={slot.start_at}
            type="button"
            onClick={() => onSelect(slot)}
            className={cn(
              "rounded-lg border px-2.5 py-2 text-center text-xs font-medium tabular-nums transition-all duration-150",
              active
                ? "border-teal-700 bg-teal-700 text-white shadow-xs"
                : "border-slate-200 bg-white text-slate-700 hover:border-teal-300 hover:bg-teal-50/50 hover:text-teal-800"
            )}
          >
            {formatTimeRange(slot.start_at, slot.end_at)}
          </button>
        );
      })}
    </div>
  );
}
