"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { getMeRequest, loginRequest, registerRequest } from "@/lib/api/auth";
import { ApiError, setUnauthorizedHandler } from "@/lib/api/client";
import {
  clearStoredToken,
  getStoredToken,
  isTokenExpired,
  setStoredToken,
} from "@/lib/auth/token";
import { assertClinicId } from "@/lib/env";
import type { UserResponse } from "@/lib/types";
import { useToast } from "@/components/ui/toast";

interface AuthContextValue {
  user: UserResponse | null;
  token: string | null;
  isHydrating: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    full_name: string;
    email: string;
    phone?: string;
    password: string;
  }) => Promise<void>;
  logout: (options?: { redirect?: boolean; reason?: string }) => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { toast } = useToast();
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserResponse | null>(null);
  const [isHydrating, setIsHydrating] = useState(true);

  const logout = useCallback(
    (options?: { redirect?: boolean; reason?: string }) => {
      clearStoredToken();
      setToken(null);
      setUser(null);
      if (options?.reason) {
        toast({
          title: "Signed out",
          description: options.reason,
          variant: "info",
        });
      }
      if (options?.redirect !== false) {
        router.replace("/login");
      }
    },
    [router, toast]
  );

  // Register global 401 handler on API client
  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearStoredToken();
      setToken(null);
      setUser(null);
      toast({
        title: "Session expired",
        description: "Please sign in again to continue.",
        variant: "error",
      });
      if (typeof window !== "undefined") {
        const currentPath = window.location.pathname;
        if (currentPath !== "/login" && currentPath !== "/register") {
          router.replace(`/login?next=${encodeURIComponent(currentPath)}`);
        }
      }
    });
    return () => setUnauthorizedHandler(null);
  }, [router, toast]);

  // Rehydrate JWT from localStorage and verify with /api/v1/auth/me
  useEffect(() => {
    let active = true;

    async function hydrate() {
      const stored = getStoredToken();
      if (!stored) {
        if (active) setIsHydrating(false);
        return;
      }

      if (isTokenExpired(stored)) {
        clearStoredToken();
        if (active) {
          setToken(null);
          setUser(null);
          setIsHydrating(false);
        }
        return;
      }

      try {
        const profile = await getMeRequest(stored);
        if (!active) return;
        setToken(stored);
        setUser(profile);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          clearStoredToken();
          setToken(null);
          setUser(null);
        } else {
          // Network outage: keep token in state so user isn't kicked out unnecessarily
          setToken(stored);
        }
      } finally {
        if (active) setIsHydrating(false);
      }
    }

    hydrate();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const clinicId = assertClinicId();
    const res = await loginRequest({
      clinic_id: clinicId,
      email: email.trim().toLowerCase(),
      password,
    });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  }, []);

  const register = useCallback(
    async (payload: {
      full_name: string;
      email: string;
      phone?: string;
      password: string;
    }) => {
      const clinicId = assertClinicId();
      const res = await registerRequest({
        clinic_id: clinicId,
        full_name: payload.full_name.trim(),
        email: payload.email.trim().toLowerCase(),
        phone: payload.phone?.trim() || null,
        password: payload.password,
      });
      setStoredToken(res.access_token);
      setToken(res.access_token);
      setUser(res.user);
    },
    []
  );

  const refreshUser = useCallback(async () => {
    const stored = getStoredToken();
    if (!stored) return;
    const profile = await getMeRequest(stored);
    setUser(profile);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isHydrating,
      isAuthenticated: Boolean(token && user),
      login,
      register,
      logout,
      refreshUser,
    }),
    [user, token, isHydrating, login, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
