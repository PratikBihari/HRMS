"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info } from "lucide-react";
import { API_BASE, apiRequest, clearStoredTokens, getStoredTokens, setStoredTokens } from "./api-client";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  avatar_url?: string | null;
  is_verified: boolean;
  mfa_enabled: boolean;
  roles: string[];
  permissions: string[];
  data_scope: string;
}

export interface AuthEmployee {
  id: string;
  employee_code: string;
  department_id?: string | null;
  branch_id?: string | null;
  designation_id?: string | null;
  status: string;
}

export interface AuthTenant {
  id: string;
  slug: string;
  name: string;
  currency: string;
  timezone: string;
}

interface ToastItem {
  id: string;
  type: "success" | "error" | "info";
  message: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  employee: AuthEmployee | null;
  tenant: AuthTenant | null;
  loading: boolean;
  darkMode: boolean;
  toggleDarkMode: () => void;
  hasPermission: (perm: string) => boolean;
  login: (email: string, password: string, tenantSlug?: string, mfaCode?: string) => Promise<{ mfaRequired?: boolean }>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  toast: (message: string, type?: "success" | "error" | "info") => void;
  unreadNotifications: number;
  refreshNotificationsCount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [employee, setEmployee] = useState<AuthEmployee | null>(null);
  const [tenant, setTenant] = useState<AuthTenant | null>(null);
  const [loading, setLoading] = useState(true);
  const [darkMode, setDarkMode] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);

  const toast = useCallback((message: string, type: "success" | "error" | "info" = "info") => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((prev) => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4000);
  }, []);

  const refreshNotificationsCount = useCallback(async () => {
    try {
      const data = await apiRequest<{ unread_count: number }>("/notifications");
      setUnreadNotifications(data.unread_count);
    } catch {
      // ignore if unauthenticated
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    const { access } = getStoredTokens();
    if (!access) {
      setUser(null);
      setEmployee(null);
      setTenant(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<{ user: AuthUser; employee: AuthEmployee | null; tenant: AuthTenant | null }>("/auth/me");
      setUser(data.user);
      setEmployee(data.employee);
      setTenant(data.tenant);
      await refreshNotificationsCount();
    } catch {
      clearStoredTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [refreshNotificationsCount]);

  useEffect(() => {
    const savedTheme = typeof window !== "undefined" ? localStorage.getItem("ydm_theme") : null;
    if (savedTheme === "dark") {
      setDarkMode(true);
      document.documentElement.classList.add("dark");
    }
    refreshProfile();
  }, [refreshProfile]);

  useEffect(() => {
    if (!user) return;
    const { access } = getStoredTokens();
    if (!access) return;
    const es = new EventSource(`${API_BASE}/notifications/stream?token=${encodeURIComponent(access)}`);
    es.addEventListener("notification", (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        setUnreadNotifications((c) => c + 1);
        toast(parsed.data?.title || "New notification", "info");
      } catch {
        // ignore parse errors
      }
    });
    return () => es.close();
  }, [user, toast]);

  const toggleDarkMode = useCallback(() => {
    setDarkMode((prev) => {
      const next = !prev;
      if (next) {
        document.documentElement.classList.add("dark");
        localStorage.setItem("ydm_theme", "dark");
      } else {
        document.documentElement.classList.remove("dark");
        localStorage.setItem("ydm_theme", "light");
      }
      return next;
    });
  }, []);

  const hasPermission = useCallback(
    (perm: string) => {
      if (!user) return false;
      return user.permissions.includes(perm) || user.permissions.includes("platform:manage");
    },
    [user]
  );

  const login = useCallback(
    async (email: string, password: string, tenantSlug?: string, mfaCode?: string) => {
      const data = await apiRequest<any>("/auth/login", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({
          email,
          password,
          tenant_slug: tenantSlug || undefined,
          mfa_code: mfaCode || undefined,
        }),
      });
      if (data.mfa_required) {
        return { mfaRequired: true };
      }
      setStoredTokens(data.access_token, data.refresh_token);
      await refreshProfile();
      return { mfaRequired: false };
    },
    [refreshProfile]
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // ignore
    } finally {
      clearStoredTokens();
      setUser(null);
      setEmployee(null);
      setTenant(null);
    }
  }, []);

  return (
    <MotionConfig reducedMotion="user">
      <AuthContext.Provider
        value={{
          user,
          employee,
          tenant,
          loading,
          darkMode,
          toggleDarkMode,
          hasPermission,
          login,
          logout,
          refreshProfile,
          toast,
          unreadNotifications,
          refreshNotificationsCount,
        }}
      >
        {children}
        <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm pointer-events-none" aria-live="polite">
          <AnimatePresence>
            {toasts.map((t) => (
              <motion.div
                key={t.id}
                initial={{ opacity: 0, y: 16, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.95 }}
                transition={{ type: "spring", stiffness: 380, damping: 28 }}
                className={`pointer-events-auto flex items-center gap-2.5 rounded-2xl px-4 py-3 text-sm font-medium shadow-xl border backdrop-blur-md ${
                  t.type === "error"
                    ? "bg-rose-600/95 text-white border-rose-500/70"
                    : t.type === "success"
                    ? "bg-emerald-600/95 text-white border-emerald-500/70"
                    : "bg-slate-900/95 text-white border-slate-700/70 dark:bg-slate-800/95"
                }`}
              >
                {t.type === "error" ? (
                  <AlertCircle className="h-4 w-4 shrink-0" />
                ) : t.type === "success" ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                ) : (
                  <Info className="h-4 w-4 shrink-0 text-sky-400" />
                )}
                <span>{t.message}</span>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </AuthContext.Provider>
    </MotionConfig>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AppProviders");
  return ctx;
}
