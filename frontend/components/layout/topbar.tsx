"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, Sparkles } from "lucide-react";
import { CLINIC_NAME } from "@/lib/constants";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  "/dashboard": {
    title: "Overview",
    subtitle: CLINIC_NAME,
  },
  "/assistant": {
    title: "AI Receptionist",
    subtitle: "Powered by LangGraph checkpoints",
  },
  "/doctors": {
    title: "Doctors",
    subtitle: "Find specialists & check live slot availability",
  },
  "/appointments": {
    title: "Appointments",
    subtitle: "Manage upcoming visits, reschedules, and cancellations",
  },
  "/settings": {
    title: "Settings",
    subtitle: "Profile, clinic context, and local preferences",
  },
  "/observability": {
    title: "Observability",
    subtitle: "Execution traces, RAG inspection, and system health",
  },
};

export function Topbar({ onOpenMobileNav }: { onOpenMobileNav: () => void }) {
  const pathname = usePathname();
  const meta =
    pageTitles[pathname] ??
    Object.entries(pageTitles).find(([key]) => pathname.startsWith(key))?.[1] ?? {
      title: "ClinicFlow AI",
      subtitle: CLINIC_NAME,
    };

  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-4 border-b border-slate-200/90 bg-white/90 px-4 backdrop-blur-sm lg:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileNav}
          aria-label="Open navigation menu"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div className="min-w-0">
          <h1 className="truncate text-sm font-semibold tracking-tight text-slate-900">
            {meta.title}
          </h1>
          <p className="hidden truncate text-[11px] text-slate-500 sm:block">
            {meta.subtitle}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        <Badge variant="brand" className="hidden sm:inline-flex">
          <span className="h-1.5 w-1.5 rounded-full bg-teal-500" />
          IST (Asia/Kolkata)
        </Badge>
        {pathname !== "/assistant" && (
          <Link href="/assistant">
            <Button size="sm" variant="secondary">
              <Sparkles className="h-3.5 w-3.5 text-teal-700" />
              <span>Ask AI</span>
            </Button>
          </Link>
        )}
      </div>
    </header>
  );
}
