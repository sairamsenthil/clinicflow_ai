"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/features/auth/auth-provider";
import { Skeleton } from "@/components/ui/skeleton";

export default function HomePage() {
  const router = useRouter();
  const { isHydrating, token } = useAuth();

  useEffect(() => {
    if (isHydrating) return;
    router.replace(token ? "/dashboard" : "/login");
  }, [isHydrating, token, router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <div className="flex w-full max-w-xs flex-col items-center gap-3 text-center">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-700 text-white shadow-sm">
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
        <Skeleton className="h-4 w-32" />
        <p className="text-xs text-slate-400">Loading ClinicFlow AI…</p>
      </div>
    </div>
  );
}
