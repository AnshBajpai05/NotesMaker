import { useEffect, useRef } from "react";
import { authQuery } from "./api";

type Handler = (data: any) => void;

/** One EventSource per page; channels like "lecture:<id>", "user:<id>", "section:<id>". */
export function useSSE(channels: (string | null | undefined)[], handlers: Record<string, Handler>) {
  const ref = useRef(handlers);
  ref.current = handlers;
  const key = channels.filter(Boolean).join(",");
  useEffect(() => {
    const auth = authQuery();
    if (!key || !auth) return;
    let es: EventSource | null = null;
    let closed = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const connect = () => {
      es = new EventSource(`/api/stream?channels=${encodeURIComponent(key)}&${auth}`);
      const names = new Set(Object.keys(ref.current));
      names.forEach((name) =>
        es!.addEventListener(name, (e) => {
          try {
            ref.current[name]?.(JSON.parse((e as MessageEvent).data));
          } catch {
            /* ignore malformed */
          }
        }),
      );
      es.onerror = () => {
        es?.close();
        if (!closed) retry = setTimeout(connect, 2000);
      };
    };
    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      es?.close();
    };
  }, [key]);
}
