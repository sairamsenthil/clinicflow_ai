"use client";

import { useCallback, useEffect, useState } from "react";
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
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string>("");

  // Load persisted threads namespaced by clinic + user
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

  // Persist thread changes back to localStorage
  useEffect(() => {
    if (!hydrated || !clinicId || !userId) return;
    saveThreads(clinicId, userId, threads);
  }, [threads, hydrated, clinicId, userId]);

  const activeThread =
    threads.find((t) => t.conversationId === activeThreadId) ?? null;

  const startNewChat = useCallback(() => {
    setActiveThreadId(null);
    setError("");
  }, []);

  const selectThread = useCallback((conversationId: string) => {
    setActiveThreadId(conversationId);
    setError("");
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
    },
    [activeThreadId],
  );

  const clearAllThreads = useCallback(() => {
    if (clinicId && userId) {
      clearStoredThreads(clinicId, userId);
    }
    setThreads([]);
    setActiveThreadId(null);
    setError("");
  }, [clinicId, userId]);

  const sendMessage = useCallback(
    async (rawText: string, options?: { retryMessageId?: string }) => {
      const content = rawText.trim();
      if (!content || sending) return;

      setError("");
      setSending(true);

      const now = new Date().toISOString();
      const targetConversationId =
        activeThreadId && !activeThreadId.startsWith("draft-")
          ? activeThreadId
          : undefined;
      const tempThreadId = targetConversationId ?? `draft-${createClientId()}`;
      const userMessageId = options?.retryMessageId ?? createClientId();

      const userMessage: ChatMessage = {
        id: userMessageId,
        role: "user",
        content,
        createdAt: now,
        status: "sent",
      };

      // Optimistically insert user message (or reset failed status on retry)
      setThreads((prev) => {
        const existingIndex = prev.findIndex(
          (t) => t.conversationId === tempThreadId,
        );
        if (existingIndex >= 0) {
          const updated = [...prev];
          const existing = updated[existingIndex];
          const nextMessages = options?.retryMessageId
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

        setActiveThreadId(resolvedId);
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : err instanceof Error
              ? err.message
              : "Unable to send your message. Please try again.";
        setError(message);

        // Mark the optimistic user message as failed so user can retry cleanly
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
        setSending(false);
      }
    },
    [activeThreadId, sending],
  );

  const confirmPendingAction = useCallback(
    async (messageId: string, confirmed: boolean) => {
      if (sending) return;
      if (!activeThreadId || activeThreadId.startsWith("draft-")) {
        setError("Unable to identify the conversation for this confirmation.");
        return;
      }

      setError("");
      setSending(true);

      try {
        const res = await confirmChatAction({
          conversation_id: activeThreadId,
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
            if (thread.conversationId !== activeThreadId) return thread;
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

        setActiveThreadId(res.conversation_id);
      } catch (err) {
        const message =
          err instanceof ApiError
            ? err.detail
            : err instanceof Error
              ? err.message
              : "Unable to process your confirmation. Please try again.";
        setError(message);
      } finally {
        setSending(false);
      }
    },
    [activeThreadId, sending],
  );

  return {
    threads,
    activeThread,
    activeThreadId,
    hydrated,
    sending,
    error,
    setError,
    startNewChat,
    selectThread,
    deleteThread,
    clearAllThreads,
    sendMessage,
    confirmPendingAction,
  };
}
