"use client";

import { LogOut, RefreshCw, ShieldCheck, Trash2 } from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { useChatThreads } from "@/hooks/use-chat-threads";
import { useToast } from "@/components/ui/toast";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CLINIC_NAME, CLINIC_TIMEZONE } from "@/lib/constants";
import { env } from "@/lib/env";

export function SettingsView() {
  const { user, logout, refreshUser } = useAuth();
  const { threads, clearAllThreads } = useChatThreads(
    user?.clinic_id,
    user?.id
  );
  const { toast } = useToast();

  async function handleRefreshProfile() {
    try {
      await refreshUser();
      toast({
        title: "Profile synced",
        description: "Refreshed account details from /api/v1/auth/me.",
        variant: "success",
      });
    } catch (err) {
      toast({
        title: "Sync failed",
        description:
          err instanceof Error ? err.message : "Could not refresh profile.",
        variant: "error",
      });
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5 p-5 lg:p-6">
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-slate-900">
          Settings
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Review your authenticated patient profile, clinic scope, and local
          browser data.
        </p>
      </div>

      {/* Patient Profile */}
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <div>
            <CardTitle>Account profile</CardTitle>
            <CardDescription>
              Loaded securely from <code className="font-mono text-[11px]">/api/v1/auth/me</code>
            </CardDescription>
          </div>
          <Button size="sm" variant="secondary" onClick={() => void handleRefreshProfile()}>
            <RefreshCw className="h-3.5 w-3.5" />
            Sync
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-3.5">
            <Avatar name={user?.full_name ?? "Patient"} size="lg" />
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <p className="truncate text-sm font-semibold text-slate-900">
                  {user?.full_name ?? "Unknown"}
                </p>
                {user?.role && (
                  <Badge variant="brand" className="capitalize">
                    {user.role}
                  </Badge>
                )}
              </div>
              <p className="truncate text-xs text-slate-500">{user?.email}</p>
            </div>
          </div>

          <dl className="grid gap-3 rounded-lg border border-slate-200/80 bg-slate-50/70 p-4 text-xs sm:grid-cols-2">
            <div>
              <dt className="text-slate-500">Patient ID</dt>
              <dd className="mt-1 font-mono text-[11px] text-slate-800 break-all">
                {user?.id ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Clinic ID</dt>
              <dd className="mt-1 font-mono text-[11px] text-slate-800 break-all">
                {user?.clinic_id ?? env.clinicId ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Clinic</dt>
              <dd className="mt-1 font-medium text-slate-800">{CLINIC_NAME}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Display timezone</dt>
              <dd className="mt-1 font-medium text-slate-800">
                {CLINIC_TIMEZONE}
              </dd>
            </div>
          </dl>
        </CardContent>
      </Card>

      {/* Local Data & Chat History */}
      <Card>
        <CardHeader>
          <CardTitle>Local conversation cache</CardTitle>
          <CardDescription>
            Conversation IDs and message previews are cached in this browser for
            quick switching. Backend LangGraph checkpoints are unaffected.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="text-xs text-slate-600">
            <span className="font-semibold tabular-nums text-slate-900">
              {threads.length}
            </span>{" "}
            saved thread{threads.length === 1 ? "" : "s"} in this browser
          </div>
          <Button
            size="sm"
            variant="secondary"
            disabled={threads.length === 0}
            onClick={() => {
              clearAllThreads();
              toast({
                title: "Local cache cleared",
                description: "Conversation list cleared from this browser.",
                variant: "info",
              });
            }}
          >
            <Trash2 className="h-3.5 w-3.5 text-rose-600" />
            Clear cached threads
          </Button>
        </CardContent>
      </Card>

      {/* Security & Session */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-teal-700" />
            Session &amp; security
          </CardTitle>
          <CardDescription>
            Authenticated via JWT bearer token scoped to {CLINIC_NAME}.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <p className="text-xs text-slate-500">
            API origin:{" "}
            <code className="font-mono text-[11px] text-slate-700">
              {env.apiUrl}
            </code>
          </p>
          <Button
            size="sm"
            variant="danger"
            onClick={() => logout({ reason: "You have been signed out." })}
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
