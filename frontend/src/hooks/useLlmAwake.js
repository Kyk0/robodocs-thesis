/** Asks the server regularly whether the language model is running. */
import { useEffect, useState } from "react";
import { fetchHealth } from "../api/index.js";

const CHECK_EVERY_MS = 60_000;

export function useLlmAwake() {
  const [awake, setAwake] = useState(null);
  useEffect(() => {
    const check = () =>
      fetchHealth()
        .then((health) => setAwake(health.llm !== false))
        .catch(() => {});
    check();
    const timer = setInterval(check, CHECK_EVERY_MS);
    return () => clearInterval(timer);
  }, []);
  return awake;
}
