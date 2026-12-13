import React, { createContext, useContext, useEffect, useState } from "react";
import { apiClient, clearTokens, getAccessToken, setTokens } from "../api/client";
import type { UserProfile } from "../types/api";

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    name: string;
    phone?: string;
    state?: string;
    district?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshProfile = async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await apiClient.getProfile();
      setUser(profile);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshProfile();
    const onUnauth = () => setUser(null);
    window.addEventListener("croppulse:unauthorized", onUnauth);
    return () => window.removeEventListener("croppulse:unauthorized", onUnauth);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiClient.login(email, password);
    setTokens(res.access_token, res.refresh_token);
    const profile = await apiClient.getProfile();
    setUser(profile);
  };

  const register = async (payload: {
    email: string;
    password: string;
    name: string;
    phone?: string;
    state?: string;
    district?: string;
  }) => {
    await apiClient.register(payload);
    await login(payload.email, payload.password);
  };

  const logout = async () => {
    await apiClient.logout();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
