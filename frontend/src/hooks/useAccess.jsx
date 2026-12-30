/** Knows when a request was refused and an access code or a new sign-in is needed. */
import { createContext, useContext, useState } from "react";
import { useAuth } from "./useAuth.jsx";

const AccessContext = createContext(null);

export function AccessProvider({ children }) {
  const auth = useAuth();
  const [needCode, setNeedCode] = useState(false);
  const [codeNumber, setCodeNumber] = useState(1);

  const value = {
    needCode,
    codeNumber,
    unauthorized: () => (auth.accounts ? auth.sessionEnded() : setNeedCode(true)),
    codeSaved: () => {
      setNeedCode(false);
      setCodeNumber((n) => n + 1);
    },
  };
  return <AccessContext value={value}>{children}</AccessContext>;
}

export const useAccess = () => useContext(AccessContext);
