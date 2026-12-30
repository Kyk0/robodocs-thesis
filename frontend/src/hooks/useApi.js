/** Loads the data of a page and keeps the reply or the error. */
import { useEffect, useState } from "react";
import { NeedCode } from "../api/index.js";
import { useAccess } from "./useAccess.jsx";

export function useApi(load, deps = []) {
  const { unauthorized } = useAccess();
  const [state, setState] = useState({ data: null, error: "" });

  useEffect(() => {
    let current = true;
    load()
      .then((data) => current && setState({ data, error: "" }))
      .catch((error) => {
        if (!current) return;
        if (error instanceof NeedCode) unauthorized();
        else setState({ data: null, error: error.message });
      });
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- load is new in every render
  }, deps);

  return state;
}
