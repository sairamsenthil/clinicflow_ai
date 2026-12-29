import { env } from "@/lib/env";
import { getStoredToken } from "@/lib/auth/token";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

type UnauthorizedHandler = () => void;

let unauthorizedHandler: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null) {
  unauthorizedHandler = handler;
}

interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  auth?: boolean;
  tokenOverride?: string;
  timeoutMs?: number;
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const record = payload as Record<string, unknown>;
  if (typeof record.detail === "string" && record.detail.trim()) {
    return record.detail;
  }
  if (Array.isArray(record.detail) && record.detail.length > 0) {
    const first = record.detail[0] as { msg?: unknown; loc?: unknown[] };
    if (typeof first?.msg === "string") {
      const field =
        Array.isArray(first.loc) && first.loc.length > 0
          ? String(first.loc[first.loc.length - 1])
          : "";
      return field ? `${field}: ${first.msg}` : first.msg;
    }
  }
  return fallback;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    body,
    auth = true,
    tokenOverride,
    timeoutMs,
    headers,
    signal,
    ...rest
  } = options;

  const finalHeaders = new Headers(headers);
  finalHeaders.set("Accept", "application/json");

  if (body !== undefined) {
    finalHeaders.set("Content-Type", "application/json");
  }

  if (auth) {
    const token = tokenOverride ?? getStoredToken();
    if (token) {
      finalHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  const controller = new AbortController();

  // timeoutMs > 0: enforce an explicit timeout.
  // timeoutMs = 0: no timeout.
  // timeoutMs omitted: no automatic timeout in development/testing.
  const timeoutId =
    timeoutMs !== undefined && timeoutMs > 0
      ? window.setTimeout(() => controller.abort(), timeoutMs)
      : undefined;

  const handleExternalAbort = () => controller.abort();

  if (signal) {
    if (signal.aborted) {
      controller.abort();
    } else {
      signal.addEventListener("abort", handleExternalAbort, {
        once: true,
      });
    }
  }

  let response: Response;

  try {
    response = await fetch(`${env.apiUrl}${path}`, {
      ...rest,
      headers: finalHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    if (controller.signal.aborted) {
      if (signal?.aborted) {
        throw new ApiError(0, "The request was cancelled.");
      }

      throw new ApiError(
        408,
        "The request timed out while waiting for the server. Please retry.",
      );
    }

    throw new ApiError(
      0,
      `Unable to reach the ClinicFlow backend at ${env.apiUrl}. Ensure FastAPI is running and CORS is enabled.`,
    );
  } finally {
    if (timeoutId !== undefined) {
      window.clearTimeout(timeoutId);
    }

    signal?.removeEventListener("abort", handleExternalAbort);
  }

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const data = isJson ? await response.json().catch(() => null) : null;

  if (!response.ok) {
    if (response.status === 401 && auth && unauthorizedHandler) {
      unauthorizedHandler();
    }

    const fallback =
      response.status === 401
        ? "Your session has expired. Please sign in again."
        : response.status === 403
          ? "You do not have permission to perform this action."
          : response.status === 409
            ? "This action conflicts with a pending or completed state. Please refresh and try again."
            : response.status === 422
              ? "Please check your request details and try again."
              : response.status >= 500
                ? "The server encountered an error. Please try again shortly."
                : `Request failed with status ${response.status}.`;

    throw new ApiError(response.status, extractErrorMessage(data, fallback));
  }

  return data as T;
}
