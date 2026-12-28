"use client";

import { MessageSquare, Plus, Trash2 } from "lucide-react";
import type { ChatThread } from "@/lib/types";
import { cn } from "@/lib/utils";
import { formatShortDate } from "@/lib/format";
import { Button } from "@/components/ui/button";

export function ConversationSidebar({
  threads,
  activeThreadId,
  onSelect,
  onNewChat,
  onDelete,
  className,
}: {
  threads: ChatThread[];
  activeThreadId: string | null;
  onSelect: (conversationId: string) => void;
  onNewChat: () => void;
  onDelete: (conversationId: string) => void;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex h-full w-64 shrink-0 flex-col border-r border-slate-200/90 bg-white",
        className
      )}
    >
      <div className="flex items-center justify-between border-b border-slate-100 p-3">
        <span className="text-xs font-semibold text-slate-800">
          Conversations
        </span>
        <Button size="sm" variant="secondary" onClick={onNewChat}>
          <Plus className="h-3.5 w-3.5" />
          New
        </Button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {threads.length === 0 ? (
          <div className="px-3 py-8 text-center">
            <MessageSquare className="mx-auto mb-2 h-5 w-5 text-slate-300" />
            <p className="text-xs font-medium text-slate-500">
              No conversations yet
            </p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Start a chat to keep checkpoint history here.
            </p>
          </div>
        ) : (
          threads.map((thread) => {
            const active = thread.conversationId === activeThreadId;
            return (
              <div
                key={thread.conversationId}
                className={cn(
                  "group relative flex items-center gap-2 rounded-lg px-2.5 py-2 transition-colors",
                  active
                    ? "bg-teal-50/90 ring-1 ring-inset ring-teal-200/70"
                    : "hover:bg-slate-50"
                )}
              >
                <button
                  type="button"
                  onClick={() => onSelect(thread.conversationId)}
                  className="min-w-0 flex-1 text-left"
                >
                  <p
                    className={cn(
                      "truncate text-xs font-medium",
                      active ? "text-teal-900" : "text-slate-800"
                    )}
                  >
                    {thread.title}
                  </p>
                  <p className="mt-0.5 flex items-center gap-1.5 text-[10px] text-slate-400">
                    <span className="tabular-nums">
                      {thread.messages.length} msgs
                    </span>
                    <span>·</span>
                    <span className="tabular-nums">
                      {formatShortDate(thread.updatedAt)}
                    </span>
                  </p>
                </button>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDelete(thread.conversationId);
                  }}
                  aria-label="Delete conversation"
                  className="rounded p-1 text-slate-300 opacity-0 transition-opacity hover:bg-white hover:text-rose-600 group-hover:opacity-100 focus-visible:opacity-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            );
          })
        )}
      </div>

      <div className="border-t border-slate-100 px-3 py-2.5 text-[10px] leading-relaxed text-slate-400">
        Threads are indexed locally and resumed via backend checkpoint IDs.
      </div>
    </div>
  );
}
