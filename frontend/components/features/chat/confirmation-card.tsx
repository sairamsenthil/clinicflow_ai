"use client";

import Link from "next/link";
import { CalendarCheck2, Clock, ShieldAlert } from "lucide-react";
import type { ChatMessage } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

export function ConfirmationCard({
  meta,
  onConfirm,
  disabled,
}: {
  meta: NonNullable<ChatMessage["meta"]>;
  onConfirm?: (confirmed: boolean) => void;
  disabled?: boolean;
}) {
  if (meta.appointmentCreated) {
    return (
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <CalendarCheck2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <div>
            <p className="text-xs font-semibold text-emerald-900">
              Appointment confirmed
            </p>
            <p className="text-[11px] text-emerald-700">
              Your booking has been recorded in your clinic schedule.
            </p>
          </div>
        </div>
        <Link href="/appointments">
          <Button size="sm" variant="secondary">
            View appointments
          </Button>
        </Link>
      </div>
    );
  }

  if (meta.requiresConfirmation || meta.interrupted) {
    return (
      <div className="mt-2.5 rounded-xl border border-amber-200 bg-amber-50/80 p-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              <p className="text-xs font-semibold text-amber-900">
                Action awaiting confirmation
              </p>
              <p className="mt-0.5 text-[11px] leading-relaxed text-amber-800">
                {meta.workflowAction
                  ? `Workflow: ${meta.workflowAction.replaceAll("_", " ")}. `
                  : ""}
                Confirm to complete this booking or decline to keep your
                schedule unchanged.
              </p>
            </div>
          </div>
          <Badge variant="warning">
            <Clock className="h-3 w-3" />
            {meta.confirmationStatus ?? "pending"}
          </Badge>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          {onConfirm && (
            <>
              <Button
                size="sm"
                variant="primary"
                disabled={disabled}
                onClick={() => onConfirm(true)}
              >
                Confirm in chat
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={disabled}
                onClick={() => onConfirm(false)}
              >
                Decline
              </Button>
            </>
          )}
          <Link href="/appointments">
            <Button size="sm" variant="ghost">
              Open Appointments
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  return null;
}
