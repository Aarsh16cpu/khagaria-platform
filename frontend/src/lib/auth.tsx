import React, { createContext, useContext, useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  CurrentUser,
  DemoOfficer,
  demoLogin,
  fetchDemoOfficers,
  fetchMe,
  getStoredToken,
  setStoredToken,
} from "./api";

interface AuthContextValue {
  user: CurrentUser | null;
  officers: DemoOfficer[];
  loading: boolean;
  error: string | null;
  switchOfficer: (officerId: number) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [officers, setOfficers] = useState<DemoOfficer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function init() {
      try {
        const list = await fetchDemoOfficers();
        if (!active) return;
        setOfficers(list);

        if (getStoredToken()) {
          try {
            const me = await fetchMe();
            if (active) setUser(me);
          } catch {
            setStoredToken(null);
          }
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load officers");
      } finally {
        if (active) setLoading(false);
      }
    }
    init();
    return () => {
      active = false;
    };
  }, []);

  async function switchOfficer(officerId: number) {
    setError(null);
    const resp = await demoLogin(officerId);
    setStoredToken(resp.access_token);
    setUser(resp.user);
    await queryClient.invalidateQueries();
  }

  function logout() {
    setStoredToken(null);
    setUser(null);
    queryClient.clear();
  }

  return (
    <AuthContext.Provider value={{ user, officers, loading, error, switchOfficer, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
