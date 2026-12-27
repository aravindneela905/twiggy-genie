"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, clearToken, readToken, saveToken } from "@/lib/api";
import type { AuthResponse, Profile } from "@/lib/types";

interface AuthContextValue {
  profile: Profile | null;
  ready: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (input: Parameters<typeof api.signup>[0]) => Promise<void>;
  updateProfile: (input: Parameters<typeof api.updateProfile>[0]) => Promise<Profile>;
  logout: () => void;
  refreshProfile: () => Promise<Profile>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [ready, setReady] = useState(false);

  const logout = useCallback(() => {
    clearToken();
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem("twiggy.conversation_id");
      window.sessionStorage.removeItem("twiggy.conversation_owner");
      window.sessionStorage.removeItem("twiggy.chat_messages");
      window.dispatchEvent(new Event("twiggy:logout"));
    }
    setProfile(null);
  }, []);

  const refreshProfile = useCallback(async () => {
    const result = await api.profile();
    setProfile(result);
    return result;
  }, []);

  const establishSession = useCallback((auth: AuthResponse) => {
    saveToken(auth.access_token);
    if (typeof window !== "undefined") {
      const previousOwner = window.sessionStorage.getItem("twiggy.conversation_owner");
      if (previousOwner && previousOwner !== auth.user.user_id) {
        window.sessionStorage.removeItem("twiggy.conversation_id");
        window.sessionStorage.removeItem("twiggy.chat_messages");
      }
      window.sessionStorage.setItem("twiggy.conversation_owner", auth.user.user_id);
    }
    setProfile(auth.user);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    establishSession(await api.login(email, password));
  }, [establishSession]);

  const signup = useCallback(async (input: Parameters<typeof api.signup>[0]) => {
    establishSession(await api.signup(input));
  }, [establishSession]);

  const updateProfile = useCallback(async (input: Parameters<typeof api.updateProfile>[0]) => {
    const result = await api.updateProfile(input);
    setProfile(result);
    return result;
  }, []);

  useEffect(() => {
    const handleUnauthorized = () => logout();
    window.addEventListener("twiggy:unauthorized", handleUnauthorized);
    const token = readToken();
    if (!token) {
      setReady(true);
    } else {
      api.profile().then(setProfile).catch(logout).finally(() => setReady(true));
    }
    return () => window.removeEventListener("twiggy:unauthorized", handleUnauthorized);
  }, [logout]);

  const value = useMemo(
    () => ({ profile, ready, login, signup, updateProfile, logout, refreshProfile }),
    [profile, ready, login, signup, updateProfile, logout, refreshProfile],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
