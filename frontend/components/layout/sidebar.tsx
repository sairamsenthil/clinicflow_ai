"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  CalendarDays,
  LayoutDashboard,
  LogOut,
  Sparkles,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Stethoscope,
} from "lucide-react";
import { APP_NAME, CLINIC_NAME } from "@/lib/constants";
import { cn } from "@/lib/utils";
import { Avatar } from "@/components/ui/avatar";
import { useAuth } from "@/components/features/auth/auth-provider";

const navItems = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/assistant", label: "AI Receptionist", icon: Sparkles },
  { href: "/doctors", label: "Doctors", icon: Stethoscope },
  { href: "/appointments", label: "Appointments", icon: CalendarDays },
  { href: "/observability", label: "Observability", icon: Activity },
];

export interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse?: () => void;
  onNavigate?: () => void;
  upcomingCount?: number;
}

export function Sidebar({
  collapsed,
  onToggleCollapse,
  onNavigate,
  upcomingCount,
}: SidebarProps) {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  return (
    <aside
      className={cn(
        "flex h-full flex-col border-r border-slate-200/90 bg-white transition-[width] duration-200",
        collapsed ? "w-[68px]" : "w-60"
      )}
    >
      {/* Brand header */}
      <div className="flex h-14 items-center justify-between border-b border-slate-100 px-3.5">
        <Link
          href="/dashboard"
          onClick={onNavigate}
          className="flex min-w-0 items-center gap-2.5"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-teal-700 text-white shadow-xs">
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
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold tracking-tight text-slate-900">
                {APP_NAME}
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {CLINIC_NAME}
              </p>
            </div>
          )}
        </Link>

        {onToggleCollapse && !collapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Collapse sidebar"
            className="rounded-md p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
          >
            <PanelLeftClose className="h-4 w-4" />
          </button>
        )}
      </div>

      {/* Expand trigger when collapsed */}
      {onToggleCollapse && collapsed && (
        <div className="flex justify-center border-b border-slate-100 py-2">
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label="Expand sidebar"
            className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
          >
            <PanelLeftOpen className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Main navigation */}
      <nav className="flex-1 space-y-1 px-2.5 py-3" aria-label="Main navigation">
        {!collapsed && (
          <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>
        )}
        {navItems.map((item) => {
          const Icon = item.icon;
          const active =
            pathname === item.href || pathname.startsWith(`${item.href}/`);
          const isAppointments = item.href === "/appointments";
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              title={collapsed ? item.label : undefined}
              className={cn(
                "group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors duration-150",
                active
                  ? "bg-teal-50 text-teal-800 ring-1 ring-inset ring-teal-200/70"
                  : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900",
                collapsed && "justify-center px-2"
              )}
            >
              <Icon
                className={cn(
                  "h-4 w-4 shrink-0",
                  active
                    ? "text-teal-700"
                    : "text-slate-400 group-hover:text-slate-700"
                )}
              />
              {!collapsed && (
                <>
                  <span className="flex-1 truncate">{item.label}</span>
                  {item.href === "/assistant" && (
                    <span
                      className="h-1.5 w-1.5 rounded-full bg-teal-500"
                      aria-hidden="true"
                    />
                  )}
                  {isAppointments &&
                    typeof upcomingCount === "number" &&
                    upcomingCount > 0 && (
                      <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold tabular-nums text-slate-600 group-hover:bg-white">
                        {upcomingCount}
                      </span>
                    )}
                </>
              )}
            </Link>
          );
        })}

        <div className="pt-4">
          {!collapsed && (
            <p className="mb-1.5 px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Account
            </p>
          )}
          <Link
            href="/settings"
            onClick={onNavigate}
            title={collapsed ? "Settings" : undefined}
            className={cn(
              "group flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors duration-150",
              pathname === "/settings"
                ? "bg-teal-50 text-teal-800 ring-1 ring-inset ring-teal-200/70"
                : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-900",
              collapsed && "justify-center px-2"
            )}
          >
            <Settings
              className={cn(
                "h-4 w-4 shrink-0",
                pathname === "/settings"
                  ? "text-teal-700"
                  : "text-slate-400 group-hover:text-slate-700"
              )}
            />
            {!collapsed && <span className="truncate">Settings</span>}
          </Link>
        </div>
      </nav>

      {/* Bottom user profile card */}
      <div className="border-t border-slate-100 p-2.5">
        <div
          className={cn(
            "flex items-center gap-2.5 rounded-lg p-2",
            collapsed ? "flex-col justify-center" : "bg-slate-50/80"
          )}
        >
          <Avatar name={user?.full_name ?? "Patient"} size="sm" />
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-slate-900">
                {user?.full_name ?? "Patient Account"}
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {user?.email ?? ""}
              </p>
            </div>
          )}
          <button
            type="button"
            onClick={() => logout({ reason: "You have been signed out." })}
            title="Sign out"
            aria-label="Sign out"
            className="rounded-md p-1.5 text-slate-400 transition-colors hover:bg-white hover:text-rose-600"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </aside>
  );
}
