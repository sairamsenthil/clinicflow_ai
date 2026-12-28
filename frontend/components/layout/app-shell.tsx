"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sparkles, X } from "lucide-react";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const isAssistant = pathname.startsWith("/assistant");

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {/* Desktop sidebar */}
      <div className="hidden lg:flex lg:shrink-0">
        <Sidebar
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((prev) => !prev)}
        />
      </div>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/30 backdrop-blur-[1px]"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 flex h-full">
            <Sidebar
              collapsed={false}
              onNavigate={() => setMobileOpen(false)}
            />
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Close navigation menu"
              className="m-2 flex h-8 w-8 items-center justify-center rounded-full bg-white text-slate-700 shadow-md"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar onOpenMobileNav={() => setMobileOpen(true)} />
        <main
          className={cn(
            "min-h-0 flex-1",
            isAssistant ? "overflow-hidden" : "overflow-y-auto"
          )}
        >
          {children}
        </main>
      </div>

      {/* Floating Intercom-style quick launcher on non-chat pages */}
      {!isAssistant && (
        <Link
          href="/assistant"
          aria-label="Open AI Receptionist"
          className="fixed right-5 bottom-5 z-30 inline-flex h-12 items-center gap-2 rounded-full bg-teal-700 px-4 text-sm font-medium text-white shadow-lg shadow-teal-900/15 transition-all hover:bg-teal-800 hover:shadow-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-600/40"
        >
          <Sparkles className="h-4 w-4" />
          <span className="hidden sm:inline">AI Receptionist</span>
        </Link>
      )}
    </div>
  );
}
