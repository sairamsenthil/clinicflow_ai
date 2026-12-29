"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { confirmChatAction, sendChatMessage } from "@/lib/api/chat";
import { ApiError } from "@/lib/api/client";
import {
  clearThreads as clearStoredThreads,
  loadThreads,
  saveThreads,
} from "@/lib/storage/chat-store";
import type { ChatMessage, ChatThread } from "@/lib/types";
import { createClientId } from "@/lib/utils";
import { truncateTitle } from "@/lib/format";

export function useChatThreads(clinicId?: string, userId?: string) {
  const [threads, setThreads] = useState<ChatThread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [hydrated, setHydrated] = useState(false);

  // Per-conversation loading & error state so threads never leak UI state.
  const [loadingByThread, setLoadingByThread] = useState<
    Record<string, boolean>
  >({});
  const [errorByThread, setErrorByThread] = useState<Record<string, string>>(
    {},
  );
  const inFlightRef = useRef<Set<string>>(new Set());

  // Load persisted threads namespaced by clinic + user.
  useEffect(() => {
    if (!clinicId || !userId) return;
    let active = true;
    const loaded = loadThreads(clinicId, userId);
    queueMicrotask(() => {
      if (!active) return;
      setThreads(loaded);
      setActiveThreadId((prev) => prev ?? loaded[0]?.conversationId ?? null);
      setHydrated(true);
    });
    return () => {
      active = false;
    };
  }, [clinicId, userId]);

  // Persist thread changes back to localStorage.
  useEffect(() => {
    if (!hydrated || !clinicId || !userId) return;
    saveThreads(clinicId, userId, threads);
  }, [threads, hydrated, clinicId, userId]);

  const activeThread =
    threads.find((t) => t.conversationId === activeThreadId) ?? null;

  const sending = Boolean(activeThreadId && loadingByThread[activeThreadId]);
  const error = activeThreadId ? (errorByThread[activeThreadId] ?? "") : "";

  const setThreadLoading = useCallback((threadId: string, value: boolean) => {
    setLoadingByThread((prev) => {
      if (value) return { ...prev, [threadId]: true };
      if (!(threadId in prev)) return prev;
      const next = { ...prev };
      delete next[threadId];
      return next;
    });
  }, []);

  const setThreadError = useCallback((threadId: string, message: string) => {
    setErrorByThread((prev) => {
      if (!message) {
        if (!(threadId in prev)) return prev;
        const next = { ...prev };
        delete next[threadId];
        return next;
      }
      return { ...prev, [threadId]: message };
    });
  }, []);

  const startNewChat = useCallback(() => {
    setActiveThreadId(null);
  }, []);

  const selectThread = useCallback((conversationId: string) => {
    setActiveThreadId(conversationId);
  }, []);

  const deleteThread = useCallback(
    (conversationId: string) => {
      setThreads((prev) => {
        const next = prev.filter((t) => t.conversationId !== conversationId);
        if (activeThreadId === conversationId) {
          setActiveThreadId(next[0]?.conversationId ?? null);
        }
        return next;
      });
      setThreadLoading(conversationId, false);
      setThreadError(conversationId, "");
      inFlightRef.current.delete(conversationId);
    },
    [activeThreadId, setThreadError, setThreadLoading],
  );

  const clearAllThreads = useCallback(() => {
    if (clinicId && userId) {
      clearStoredThreads(clinicId, userId);
    }
    setThreads([]);
    setActiveThreadId(null);
    setLoadingByThread({});
    setErrorByThread({});
    inFlightRef.current.clear();
  }, [clinicId, userId]);

  const sendMessage = useCallback(
    async (rawText: string, options?: { retryMessageId?: string }) => {
      const content = rawText.trim();
      if (!content) return;

      const targetConversationId =
        activeThreadId && !activeThreadId.startsWith("draft-")
          ? activeThreadId
          : undefined;
      const tempThreadId = targetConversationId ?? `draft-${createClientId()}`;

      // Prevent duplicate concurrent submissions within the same conversation.
      if (inFlightRef.current.has(tempThreadId)) return;
      inFlightRef.current.add(tempThreadId);

      setThreadError(tempThreadId, "");
      setThreadLoading(tempThreadId, true);

      const now = new Date().toISOString();
      const userMessageId = options?.retryMessageId ?? createClientId();

      const userMessage: ChatMessage = {
        id: userMessageId,
        role: "user",
        content,
        createdAt: now,
        status: "sent",
      };

      // Optimistically insert user message (or update failed message in-place on retry).
      setThreads((prev) => {
        const existingIndex = prev.findIndex(
          (t) => t.conversationId === tempThreadId,
        );
        if (existingIndex >= 0) {
          const updated = [...prev];
          const existing = updated[existingIndex];
          const alreadyExists = existing.messages.some(
            (m) => m.id === userMessageId,
          );
          const nextMessages = alreadyExists
            ? existing.messages.map((m) =>
                m.id === userMessageId ? { ...m, status: "sent" as const } : m,
              )
            : [...existing.messages, userMessage];
          updated[existingIndex] = {
            ...existing,
            messages: nextMessages,
            updatedAt: now,
          };
          return updated.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
        }

        const newThread: ChatThread = {
          conversationId: tempThreadId,
          title: truncateTitle(content),
          messages: [userMessage],
          createdAt: now,
          updatedAt: now,
        };
        return [newThread, ...prev];
      });

      if (!activeThreadId) {
        setActiveThreadId(tempThreadId);
      }

      try {
        const res = await sendChatMessage({
          message: content,
          ...(targetConversationId
            ? { conversation_id: targetConversationId }
            : {}),
        });

        const assistantMessage: ChatMessage = {
          id: createClientId(),
          role: "assistant",
          content: res.response,
          createdAt: new Date().toISOString(),
          status: "sent",
          meta: {
            requiresConfirmation: res.requires_confirmation,
            confirmationStatus: res.confirmation_status,
            workflowAction: res.workflow_action,
            appointmentCreated: res.appointment_created,
            interrupted: res.interrupted,
          },
        };

        const resolvedId = res.conversation_id;

        setThreads((prev) => {
          const next = prev.map((thread) => {
            if (thread.conversationId !== tempThreadId) return thread;
            return {
              ...thread,
              conversationId: resolvedId,
              messages: [...thread.messages, assistantMessage],
              updatedAt: assistantMessage.createdAt,
            };
          });
          return next.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
        });

        // Only update activeThreadId if the user is still viewing this draft/thread.
        setActiveThreadId((curr) => (curr === tempThreadId ? resolvedId : curr));
        setThreadError(resolvedId, "");
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : err instanceof Error
              ? err.message
              : "Unable to send your message. Please try again.";
        setThreadError(tempThreadId, message);

        setThreads((prev) =>
          prev.map((thread) => {
            if (thread.conversationId !== tempThreadId) return thread;
            return {
              ...thread,
              messages: thread.messages.map((m) =>
                m.id === userMessageId ? { ...m, status: "failed" } : m,
              ),
            };
          }),
        );
      } finally {
        setThreadLoading(tempThreadId, false);
        inFlightRef.current.delete(tempThreadId);
      }
    },
    [activeThreadId, setThreadError, setThreadLoading],
  );

  const confirmPendingAction = useCallback(
    async (threadId: string, messageId: string, confirmed: boolean) => {
      if (!threadId || threadId.startsWith("draft-")) {
        if (threadId) {
          setThreadError(
            threadId,
            "Unable to identify the conversation for this confirmation.",
          );
        }
        return;
      }

      if (inFlightRef.current.has(threadId)) return;
      inFlightRef.current.add(threadId);

      setThreadError(threadId, "");
      setThreadLoading(threadId, true);

      try {
        const res = await confirmChatAction({
          conversation_id: threadId,
          confirmed,
        });

        const assistantMessage: ChatMessage = {
          id: createClientId(),
          role: "assistant",
          content: res.response,
          createdAt: new Date().toISOString(),
          status: "sent",
          meta: {
            requiresConfirmation: res.requires_confirmation,
            confirmationStatus: res.confirmation_status,
            workflowAction: res.workflow_action,
            appointmentCreated: res.appointment_created,
            interrupted: res.interrupted,
          },
        };

        // Clear the pending confirmation state only after a successful resume response.
        setThreads((prev) => {
          const next = prev.map((thread) => {
            if (thread.conversationId !== threadId) return thread;
            return {
              ...thread,
              conversationId: res.conversation_id,
              messages: [
                ...thread.messages.map((m) =>
                  m.id === messageId
                    ? {
                        ...m,
                        meta: {
                          ...m.meta,
                          requiresConfirmation: false,
                          interrupted: false,
                          confirmationStatus: res.confirmation_status,
                        },
                      }
                    : m,
                ),
                assistantMessage,
              ],
              updatedAt: assistantMessage.createdAt,
            };
          });
          return next.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
        });

        setActiveThreadId((curr) =>
          curr === threadId ? res.conversation_id : curr,
        );
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : err instanceof Error
              ? err.message
              : "Unable to process your confirmation. Please try again.";
        setThreadError(threadId, message);
      } finally {
        setThreadLoading(threadId, false);
        inFlightRef.current.delete(threadId);
      }
    },
    [setThreadError, setThreadLoading],
  );

  return {
    threads,
    activeThread,
    activeThreadId,
    hydrated,
    sending,
    error,
    startNewChat,
    selectThread,
    deleteThread,
    clearAllThreads,
    sendMessage,
    confirmPendingAction,
  };
}
