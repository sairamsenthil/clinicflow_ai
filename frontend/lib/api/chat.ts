import { apiRequest } from "@/lib/api/client";
import type {
  ChatConfirmationRequest,
  ChatRequest,
  ChatResponse,
} from "@/lib/types";

export function sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
  return apiRequest<ChatResponse>("/api/v1/chat/", {
    method: "POST",
    body: payload,
    auth: true,
  });
}

export function confirmChatAction(
  payload: ChatConfirmationRequest,
): Promise<ChatResponse> {
  return apiRequest<ChatResponse>("/api/v1/chat/confirmation", {
    method: "POST",
    body: payload,
    auth: true,
  });
}
