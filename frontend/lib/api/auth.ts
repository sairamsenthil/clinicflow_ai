import { apiRequest } from "@/lib/api/client";
import type {
  AuthResponse,
  LoginRequest,
  PatientRegistrationRequest,
  UserResponse,
} from "@/lib/types";

export function loginRequest(payload: LoginRequest): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/api/v1/auth/login", {
    method: "POST",
    body: payload,
    auth: false,
  });
}

export function registerRequest(
  payload: PatientRegistrationRequest
): Promise<AuthResponse> {
  return apiRequest<AuthResponse>("/api/v1/auth/register", {
    method: "POST",
    body: payload,
    auth: false,
  });
}

export function getMeRequest(tokenOverride?: string): Promise<UserResponse> {
  return apiRequest<UserResponse>("/api/v1/auth/me", {
    method: "GET",
    auth: true,
    tokenOverride,
  });
}
