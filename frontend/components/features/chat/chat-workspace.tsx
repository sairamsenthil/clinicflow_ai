"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { History, Plus, Sparkles, X } from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { useChatThreads } from "@/hooks/use-chat-threads";
import { ConversationSidebar } from "@/components/features/chat/conversation-sidebar";
import { ChatEmptyState } from "@/components/features/chat/chat-empty-state";
import { MessageBubble } from "@/components/features/chat/message-bubble";
import { ChatComposer } from "@/components/features/chat/chat-composer";
import { TypingIndicator } from "@/components/features/chat/typing-indicator";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { shortId } from "@/lib/format";

export function ChatWorkspace() {
  const { user } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const consumedPromptRef = useRef<string | null>(null);

  const {
    threads,
    activeThread,
    activeThreadId,
    hydrated,
    sending,
    error,
    startNewChat,
    selectThread,
    deleteThread,
    sendMessage,
    confirmPendingAction,
  } = useChatThreads(user?.clinic_id, user?.id);

  // Auto-scroll on new messages or thinking indicator
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeThread?.messages.length, sending]);

  // Handle ?prompt=... or ?thread=... handoffs from Dashboard/Doctors
  useEffect(() => {
    if (!hydrated) return;

    const requestedThread = searchParams.get("thread");
    if (requestedThread) {
      selectThread(requestedThread);
    }

    const initialPrompt = searchParams.get("prompt");
    if (initialPrompt && consumedPromptRef.current !== initialPrompt) {
      consumedPromptRef.current = initialPrompt;
      startNewChat();
      void sendMessage(initialPrompt);
      router.replace("/assistant");
    }
  }, [hydrated, searchParams, selectThread, startNewChat, sendMessage, router]);

  return (
    <div className="flex h-full overflow-hidden bg-slate-50">
      {/* Desktop conversation history sidebar */}
      <div className="hidden md:flex md:shrink-0">
        <ConversationSidebar
          threads={threads}
          activeThreadId={activeThreadId}
          onSelect={selectThread}
          onNewChat={startNewChat}
          onDelete={deleteThread}
        />
      </div>

      {/* Mobile history slide-over */}
      {mobileHistoryOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-slate-950/30 backdrop-blur-[1px]"
            onClick={() => setMobileHistoryOpen(false)}
            aria-hidden="true"
          />
          <div className="relative z-10 flex h-full">
            <ConversationSidebar
              threads={threads}
              activeThreadId={activeThreadId}
              onSelect={(id) => {
                selectThread(id);
                setMobileHistoryOpen(false);
              }}
              onNewChat={() => {
                startNewChat();
                setMobileHistoryOpen(false);
              }}
              onDelete={deleteThread}
            />
            <button
              type="button"
              onClick={() => setMobileHistoryOpen(false)}
              aria-label="Close conversations panel"
              className="m-2 flex h-8 w-8 items-center justify-center rounded-full bg-white text-slate-700 shadow-md"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main chat canvas */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Compact thread header */}
        <div className="flex h-12 shrink-0 items-center justify-between gap-3 border-b border-slate-200/80 bg-white/80 px-4 backdrop-blur-xs">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setMobileHistoryOpen(true)}
              className="inline-flex h-7 items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2 text-xs font-medium text-slate-600 md:hidden"
            >
              <History className="h-3.5 w-3.5" />
              History
            </button>
            <Sparkles className="hidden h-4 w-4 shrink-0 text-teal-700 sm:block" />
            <p className="truncate text-xs font-semibold text-slate-800">
              {activeThread ? activeThread.title : "New conversation"}
            </p>
            {activeThread && !activeThread.conversationId.startsWith("draft-") && (
              <Badge variant="outline" className="hidden font-mono text-[10px] sm:inline-flex">
                ID: {shortId(activeThread.conversationId)}
              </Badge>
            )}
          </div>

          <Button size="sm" variant="ghost" onClick={startNewChat}>
            <Plus className="h-3.5 w-3.5" />
            New chat
          </Button>
        </div>

        {/* Non-patient role safety banner */}
        {user && user.role !== "patient" && (
          <div className="mx-auto w-full max-w-3xl px-4 pt-3">
            <Alert variant="warning" title="Patient role required">
              Your account role is <strong>{user.role}</strong>. The AI
              receptionist chat endpoint currently accepts patient accounts
              only.
            </Alert>
          </div>
        )}

        {/* Messages viewport */}
        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5">
          {!activeThread || activeThread.messages.length === 0 ? (
            <ChatEmptyState onSelectPrompt={(prompt) => void sendMessage(prompt)} />
          ) : (
            <div className="mx-auto flex max-w-3xl flex-col gap-5">
              {activeThread.messages.map((message, index) => {
                // Show active confirm/decline buttons only on the latest pending message.
                const isLatest = index === activeThread.messages.length - 1;
                const messageForRender =
                  !isLatest &&
                  (message.meta?.requiresConfirmation ||
                    message.meta?.interrupted)
                    ? {
                        ...message,
                        meta: {
                          ...message.meta,
                          requiresConfirmation: false,
                          interrupted: false,
                        },
                      }
                    : message;
                return (
                  <MessageBubble
                    key={message.id}
                    message={messageForRender}
                    disabled={sending}
                    onRetry={(msg) =>
                      void sendMessage(msg.content, { retryMessageId: msg.id })
                    }
                    onConfirm={(messageId, confirmed) =>
                      void confirmPendingAction(
                        activeThread.conversationId,
                        messageId,
                        confirmed,
                      )
                    }
                  />
                );
              })}

              {sending && <TypingIndicator />}

              {error && (
                <Alert variant="error" title="Message could not be processed">
                  {error}
                </Alert>
              )}

              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {/* Composer footer */}
        <div className="shrink-0 border-t border-slate-200/80 bg-slate-50/90 px-4 pt-3 pb-4">
          <div className="mx-auto max-w-3xl">
            <ChatComposer
              onSend={(msg) => void sendMessage(msg)}
              disabled={sending || (Boolean(user) && user?.role !== "patient")}
            />
            <p className="mt-2 text-center text-[11px] text-slate-400">
              AI responses are grounded in clinic policies & records. For urgent
              dental emergencies, call the clinic directly.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
