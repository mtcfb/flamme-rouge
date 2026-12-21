import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { apiGet, apiSend, getToken, setToken } from "./client";
import type { Role, User } from "./types";

type Auth = {
  user: User | null;
  ready: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
  roles: (organisationId: number) => Set<Role>;
};

const AuthContext = createContext<Auth | null>(null);

/** Signed-in user; the token lives in sessionStorage, so closing the tab signs out. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      setReady(true);
      return;
    }
    apiGet<User>("/auth/me")
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setReady(true));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const body = await apiSend<{ token: string; user: User }>("POST", "/auth/login", { email, password });
    setToken(body.token);
    setUser(body.user);
    return body.user;
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo<Auth>(
    () => ({
      user,
      ready,
      login,
      logout,
      roles: (organisationId: number) =>
        new Set(
          (user?.memberships ?? [])
            .filter((m) => m.organisation_id === organisationId)
            .map((m) => m.role),
        ),
    }),
    [user, ready, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth outside AuthProvider");
  return auth;
}
