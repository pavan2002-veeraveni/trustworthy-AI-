import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { AuthSession, AuthUser, Role } from "../types";
import { get, getToken, post, registerUnauthorizedHandler, setToken } from "./api";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  hasRole: (...roles: Role[]) => boolean;
  can: (permission: string) => boolean;
  login: (username: string, password: string) => Promise<AuthUser>;
  register: (input: { username: string; email: string; full_name: string; password: string }) => Promise<AuthUser>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState<boolean>(() => Boolean(getToken()));

  const clearSession = useCallback(() => {
    setToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    registerUnauthorizedHandler(clearSession);
    return () => registerUnauthorizedHandler(null);
  }, [clearSession]);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setLoading(false);
      return;
    }
    get<AuthUser>("/auth/me")
      .then((me) => setUser(me))
      .catch(() => clearSession())
      .finally(() => setLoading(false));
  }, [clearSession]);

  const applySession = useCallback((session: AuthSession) => {
    setToken(session.access_token);
    setUser(session.user);
    queryClient.clear();
    return session.user;
  }, [queryClient]);

  const login = useCallback(async (username: string, password: string) => {
    const session = await post<AuthSession>("/auth/login", { username, password });
    return applySession(session);
  }, [applySession]);

  const register = useCallback(async (input: { username: string; email: string; full_name: string; password: string }) => {
    const session = await post<AuthSession>("/auth/register", input);
    return applySession(session);
  }, [applySession]);

  const logout = useCallback(async () => {
    try { await post("/auth/logout"); } catch { /* ignore */ }
    clearSession();
  }, [clearSession]);

  const hasRole = useCallback((...roles: Role[]) => Boolean(user && roles.includes(user.role)), [user]);
  const can = useCallback((permission: string) => Boolean(user?.permissions?.includes(permission)), [user]);

  return (
    <AuthContext.Provider value={{ user, loading, hasRole, can, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
