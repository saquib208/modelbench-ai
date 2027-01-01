"use client";

import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { ApiError, api } from "@/lib/api";
import type { PrincipalPayload } from "@/lib/types";

export type AuthMode = "off" | "local" | null;

interface AuthContextValue {
  ready: boolean;
  authMode: AuthMode;
  setupRequired: boolean;
  demoAvailable: boolean;
  isDemo: boolean;
  principal: PrincipalPayload | null;
  intentionalLogout: boolean;
  can: (permission: string) => boolean;
  login: (email: string, password: string) => Promise<void>;
  setup: (email: string, name: string, password: string) => Promise<void>;
  enterDemo: () => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<{
    setupRequired: boolean;
    principal: PrincipalPayload | null;
  }>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);
  const [authMode, setAuthMode] = useState<AuthMode>(null);
  const [setupRequired, setSetupRequired] = useState(false);
  const [demoAvailable, setDemoAvailable] = useState(false);
  const [principal, setPrincipal] = useState<PrincipalPayload | null>(null);
  const [intentionalLogout, setIntentionalLogout] = useState(false);

  const refresh = useCallback(async () => {
    const status = await api.auth.status();
    setAuthMode(status.auth_mode);
    setSetupRequired(status.setup_required);
    setDemoAvailable(Boolean(status.demo_available));
    if (status.auth_mode === "off") {
      setDemoAvailable(false);
      const me = await api.auth.me();
      setPrincipal(me);
      return { setupRequired: false, principal: me };
    }
    if (status.setup_required) {
      setPrincipal(null);
      return { setupRequired: true, principal: null };
    }
    try {
      const me = await api.auth.me();
      setPrincipal(me);
      return { setupRequired: status.setup_required, principal: me };
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        setPrincipal(null);
        return { setupRequired: status.setup_required, principal: null };
      }
      throw error;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    const timeout = window.setTimeout(() => {
      if (!cancelled) setReady(true);
    }, 8000);
    void refresh()
      .catch(() => undefined)
      .finally(() => {
        window.clearTimeout(timeout);
        if (!cancelled) setReady(true);
      });
    return () => {
      cancelled = true;
      window.clearTimeout(timeout);
    };
  }, [refresh]);

  useEffect(() => {
    const handleUnauthorized = () => {
      if (authMode !== "local") return;
      setIntentionalLogout(false);
      setPrincipal(null);
      if (pathname !== "/login") {
        const nextPath = `${pathname}${window.location.search}`;
        router.replace(`/login?expired=1&next=${encodeURIComponent(nextPath)}`);
      }
    };
    window.addEventListener("modelbench:unauthorized", handleUnauthorized);
    return () => {
      window.removeEventListener("modelbench:unauthorized", handleUnauthorized);
    };
  }, [authMode, pathname, router]);

  const login = useCallback(async (email: string, password: string) => {
    const me = await api.auth.login({ email, password });
    setIntentionalLogout(false);
    setPrincipal(me);
    setSetupRequired(false);
  }, []);

  const setup = useCallback(async (email: string, name: string, password: string) => {
    const me = await api.auth.setup({ email, name, password });
    setIntentionalLogout(false);
    setPrincipal(me);
    setSetupRequired(false);
  }, []);

  const enterDemo = useCallback(async () => {
    const me = await api.auth.demo();
    setIntentionalLogout(false);
    setPrincipal(me);
    setSetupRequired(false);
  }, []);

  const logout = useCallback(async () => {
    setIntentionalLogout(true);
    try {
      await api.auth.logout();
    } finally {
      setPrincipal(null);
    }
  }, []);

  const isDemo = Boolean(principal?.demo);

  const can = useCallback(
    (permission: string) => {
      if (!principal) return false;
      return (
        principal.permissions.includes("*") ||
        principal.permissions.includes(permission)
      );
    },
    [principal],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      ready,
      authMode,
      setupRequired,
      demoAvailable,
      isDemo,
      principal,
      intentionalLogout,
      can,
      login,
      setup,
      enterDemo,
      logout,
      refresh,
    }),
    [
      ready,
      authMode,
      setupRequired,
      demoAvailable,
      isDemo,
      principal,
      intentionalLogout,
      can,
      login,
      setup,
      enterDemo,
      logout,
      refresh,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}
