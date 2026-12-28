import type { ReactNode } from "react";
import { ShieldCheck, Sparkles, CalendarCheck2 } from "lucide-react";
import { APP_NAME, CLINIC_NAME } from "@/lib/constants";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-2">
      {/* Left clinical brand panel */}
      <div className="relative hidden flex-col justify-between overflow-hidden border-r border-slate-200 bg-slate-950 p-10 text-white lg:flex">
        <div
          className="pointer-events-none absolute inset-0 opacity-35"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 20%, rgba(20, 184, 166, 0.35), transparent 45%), radial-gradient(circle at 80% 80%, rgba(15, 118, 110, 0.25), transparent 45%)",
          }}
        />
        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-600 text-white shadow-sm">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              className="h-5 w-5"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M12 3c-2.8 0-5 1.8-5 4.8 0 2 .6 3.7 1 5.6.5 2.4 1.1 5.8 2.4 7.1.7.7 1.4-.4 1.6-2.4.1-1 .6-1.6 1-1.6s.9.6 1 1.6c.2 2 .9 3.1 1.6 2.4 1.3-1.3 1.9-4.7 2.4-7.1.4-1.9 1-3.6 1-5.6C19 4.8 14.8 3 12 3z" />
            </svg>
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight">{APP_NAME}</p>
            <p className="text-xs text-slate-400">{CLINIC_NAME}</p>
          </div>
        </div>

        <div className="relative z-10 max-w-md space-y-6">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight text-white">
            Intelligent dental care coordination, available 24/7.
          </h2>
          <p className="text-sm leading-relaxed text-slate-300">
            Ask about clinic policies, discover dental specialists, inspect
            real-time availability, and manage your visits seamlessly through
            one calm workspace.
          </p>

          <div className="space-y-3 pt-2">
            <div className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/5 p-3.5">
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <p className="text-xs font-medium text-white">
                  Checkpoint-backed AI receptionist
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Continue multi-turn conversations across sessions without
                  losing context.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/5 p-3.5">
              <CalendarCheck2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <p className="text-xs font-medium text-white">
                  Real-time slot scheduling
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Idempotent bookings, instant rescheduling, and transparent
                  status tracking.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/5 p-3.5">
              <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <p className="text-xs font-medium text-white">
                  Clinic-isolated patient access
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Secured by JWT authentication scoped strictly to your clinic
                  record.
                </p>
              </div>
            </div>
          </div>
        </div>

        <p className="relative z-10 text-xs text-slate-500">
          For urgent dental emergencies, please contact the clinic directly.
        </p>
      </div>

      {/* Right form panel */}
      <div className="flex flex-col items-center justify-center px-6 py-12 sm:px-10">
        <div className="mb-8 flex items-center gap-2.5 lg:hidden">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-white">
            <svg
              viewBox="0 0 24 24"
              fill="none"
              className="h-4 w-4"
              stroke="currentColor"
              strokeWidth={2}
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M12 3c-2.8 0-5 1.8-5 4.8 0 2 .6 3.7 1 5.6.5 2.4 1.1 5.8 2.4 7.1.7.7 1.4-.4 1.6-2.4.1-1 .6-1.6 1-1.6s.9.6 1 1.6c.2 2 .9 3.1 1.6 2.4 1.3-1.3 1.9-4.7 2.4-7.1.4-1.9 1-3.6 1-5.6C19 4.8 14.8 3 12 3z" />
            </svg>
          </div>
          <span className="text-sm font-semibold text-slate-900">
            {APP_NAME}
          </span>
        </div>
        {children}
      </div>
    </div>
  );
}
