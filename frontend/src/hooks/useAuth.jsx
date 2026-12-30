/** Who is signed in, and whether the server uses accounts or one shared code. */
import { createContext, useContext, useEffect, useState } from "react";
import { fetchAuthMode, fetchMe, logout } from "../api/index.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [mode, setMode] = useState(null);
  const [user, setUser] = useState(null);

  useEffect(() => {
    fetchAuthMode().then(async (found) => {
      if (found === "accounts") setUser(await fetchMe().catch(() => null));
      setMode(found);
    });
  }, []);

  const refresh = () => fetchMe().then(setUser);
  const value = {
    mode,
    user,
    ready: mode !== null,
    accounts: mode === "accounts",
    sessionEnded: () => setUser(null),
    refresh,
    signOut: () =>
      logout()
        .catch(() => {})
        .then(() => setUser(null)),
  };
  return <AuthContext value={value}>{children}</AuthContext>;
}

export const useAuth = () => useContext(AuthContext);
