"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { AlertCircle, Check, Copy, RotateCcw, Sparkles } from "lucide-react";
import type { ChatMessage } from "@/lib/types";
import { cn } from "@/lib/utils";
import { formatTime } from "@/lib/format";
import { ConfirmationCard } from "@/components/features/chat/confirmation-card";

export function MessageBubble({
  message,
  onRetry,
  onConfirm,
  disabled,
}: {
  message: ChatMessage;
  onRetry?: (message: ChatMessage) => void;
  onConfirm?: (messageId: string, confirmed: boolean) => void;
  disabled?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard unavailable
    }
  }

  if (isUser) {
    return (
      <div className="flex flex-col items-end gap-1">
        <div
          className={cn(
            "max-w-[82%] rounded-2xl rounded-br-sm px-4 py-2.5 text-sm leading-relaxed shadow-xs",
            message.status === "failed"
              ? "border border-rose-200 bg-rose-50 text-rose-900"
              : "bg-teal-700 text-white"
          )}
        >
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
        </div>

        <div className="flex items-center gap-2 px-1 text-[11px] text-slate-400">
          {message.status === "failed" ? (
            <>
              <span className="inline-flex items-center gap-1 text-rose-600">
                <AlertCircle className="h-3 w-3" />
                Failed to send
              </span>
              {onRetry && (
                <button
                  type="button"
                  onClick={() => onRetry(message)}
                  className="inline-flex items-center gap-1 font-medium text-rose-700 hover:underline"
                >
                  <RotateCcw className="h-3 w-3" />
                  Retry
                </button>
              )}
            </>
          ) : (
            <span className="tabular-nums">{formatTime(message.createdAt)}</span>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="group flex items-start gap-3">
      <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-teal-50 text-teal-700 ring-1 ring-inset ring-teal-200/80">
        <Sparkles className="h-3.5 w-3.5" />
      </div>

      <div className="min-w-0 max-w-[86%] flex-1">
        <div className="rounded-2xl rounded-tl-sm border border-slate-200/90 bg-white px-4 py-3 text-sm leading-relaxed text-slate-800 shadow-xs">
          <div className="cf-prose break-words">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
          {message.meta && (
            <ConfirmationCard
              meta={message.meta}
              onConfirm={
                onConfirm
                  ? (confirmed) => onConfirm(message.id, confirmed)
                  : undefined
              }
              disabled={disabled}
            />
          )}
        </div>

        <div className="mt-1 flex items-center gap-2 px-1 text-[11px] text-slate-400">
          <span className="tabular-nums">{formatTime(message.createdAt)}</span>
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1 rounded px-1 py-0.5 text-slate-400 opacity-0 transition-opacity hover:bg-slate-100 hover:text-slate-700 group-hover:opacity-100 focus-visible:opacity-100"
            aria-label="Copy response"
          >
            {copied ? (
              <>
                <Check className="h-3 w-3 text-emerald-600" />
                <span className="text-emerald-600">Copied</span>
              </>
            ) : (
              <>
                <Copy className="h-3 w-3" />
                <span>Copy</span>
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
