"use client";

import { useState } from "react";
import type { AppointmentResponse } from "@/lib/types";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { formatDateTime } from "@/lib/format";

export function CancelModal({
  appointment,
  doctorLabel,
  onClose,
  onCancel,
}: {
  appointment: AppointmentResponse | null;
  doctorLabel: string;
  onClose: () => void;
  onCancel: (appointmentId: string) => Promise<unknown>;
}) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!appointment) return null;

  async function handleConfirm() {
    if (!appointment) return;
    setSubmitting(true);
    setError("");
    try {
      await onCancel(appointment.id);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to cancel appointment."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog
      open={Boolean(appointment)}
      onClose={onClose}
      title="Cancel appointment?"
      description="This action will release the slot and mark your visit as cancelled."
      maxWidthClassName="max-w-md"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={submitting}>
            Keep appointment
          </Button>
          <Button
            variant="danger"
            onClick={() => void handleConfirm()}
            loading={submitting}
          >
            Yes, cancel visit
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-3 text-xs">
          <p className="font-semibold text-slate-900">{doctorLabel}</p>
          <p className="mt-1 text-slate-600 tabular-nums">
            {formatDateTime(appointment.start_at)} (IST)
          </p>
        </div>

        <Alert variant="warning">
          Review the clinic&apos;s cancellation policy in the AI Receptionist if
          you are cancelling close to your scheduled time.
        </Alert>

        {error && <Alert variant="error">{error}</Alert>}
      </div>
    </Dialog>
  );
}
