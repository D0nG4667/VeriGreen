"use client";

import { getNeonHealth, getRuntimeStatus } from "@/lib/api";
import type { NeonHealthResponse, RuntimeStatusResponse } from "@/lib/schemas";
import {
  type ReactNode,
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

export type RuntimeConnectionState = "checking" | "online" | "offline";

interface RuntimeStatusContextValue {
  connectionState: RuntimeConnectionState;
  apiStatus: RuntimeStatusResponse | null;
  neonHealth: NeonHealthResponse | null;
  lastCheckedIso: string | null;
  recheck: () => Promise<void>;
}

const RuntimeStatusContext = createContext<RuntimeStatusContextValue>({
  connectionState: "checking",
  apiStatus: null,
  neonHealth: null,
  lastCheckedIso: null,
  recheck: async () => {},
});

export function RuntimeStatusProvider({ children }: Readonly<{ children: ReactNode }>) {
  const [connectionState, setConnectionState] = useState<RuntimeConnectionState>("checking");
  const [apiStatus, setApiStatus] = useState<RuntimeStatusResponse | null>(null);
  const [neonHealth, setNeonHealth] = useState<NeonHealthResponse | null>(null);
  const [lastCheckedIso, setLastCheckedIso] = useState<string | null>(null);
  const seqRef = useRef<number>(0);

  const recheck = useCallback(async () => {
    const seq = ++seqRef.current;
    setConnectionState("checking");
    const [apiRes, neonRes] = await Promise.all([getRuntimeStatus(), getNeonHealth()]);
    if (seq !== seqRef.current) return;
    setApiStatus(apiRes.status);
    setNeonHealth(neonRes);
    setConnectionState(apiRes.online ? "online" : "offline");
    setLastCheckedIso(new Date().toISOString());
  }, []);

  useEffect(() => {
    void recheck();
    const onBrowserNetChange = () => {
      void recheck();
    };
    window.addEventListener("online", onBrowserNetChange);
    window.addEventListener("offline", onBrowserNetChange);
    return () => {
      window.removeEventListener("online", onBrowserNetChange);
      window.removeEventListener("offline", onBrowserNetChange);
    };
  }, [recheck]);

  return (
    <RuntimeStatusContext.Provider
      value={{ connectionState, apiStatus, neonHealth, lastCheckedIso, recheck }}
    >
      {children}
    </RuntimeStatusContext.Provider>
  );
}

export function useRuntimeStatus(): RuntimeStatusContextValue {
  return useContext(RuntimeStatusContext);
}
