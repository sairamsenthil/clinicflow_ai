import { Suspense, type ReactNode } from "react";
import { AuthGuard } from "@/components/features/auth/auth-guard";
import { AppShell } from "@/components/layout/app-shell";
import { Skeleton } from "@/components/ui/skeleton";

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen bg-slate-50 p-6">
          <Skeleton className="h-8 w-48" />
        </div>
      }
    >
      <AuthGuard>
        <AppShell>{children}</AppShell>
      </AuthGuard>
    </Suspense>
  );
}
