import { useState, useEffect } from "react";
import { load } from "../services/api";
export function useResource(path, version) {
  const [result, set] = useState({});
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    set({});
    load(path, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) set({ data });
      })
      .catch(() => {
        if (!controller.signal.aborted) set({ error: true });
      });
    return () => controller.abort();
  }, [path, version]);
  return result;
}
