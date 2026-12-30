import { useCallback, useEffect, useRef, useState } from "react";
import { eventData } from "./event-stream";
import type {
  LiveCommand,
  LiveView,
  LiveStreamEvent,
  StreamingFeedback,
} from "./live-types";

export function useLiveSession() {
  const [view, setView] = useState<LiveView>();
  const [guest, setGuest] = useState(false);
  const [error, setError] = useState("");
  const [streaming, setStreaming] = useState<StreamingFeedback>();
  const sending = useRef(false);
  const [busy, setBusy] = useState(false);
  const mounted = useRef(true);
  const sessionVersion = useRef(0);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const apply = useCallback((next: LiveView) => {
    if (mounted.current) {
      setGuest(false);
      setView((previous) =>
        !previous ||
        next.identity !== previous.identity ||
        next.revision >= previous.revision
          ? next
          : previous,
      );
    }
  }, []);
  const clearSession = useCallback((status: 401 | 403) => {
    sessionVersion.current++;
    setView(undefined);
    setStreaming(undefined);
    setError(status === 403 ? "当前账号没有访问权限。" : "");
    setGuest(status === 401);
  }, []);
  const refresh = useCallback(async () => {
    const version = sessionVersion.current;
    const current = () => mounted.current && version === sessionVersion.current;
    try {
      const r = await fetch("/functions/v1/app/api/live/state", {
        headers: { "X-Atlas-Request": "1" },
        signal: AbortSignal.timeout(10000),
      });
      if (!current()) return;
      if (r.status === 401 || r.status === 403) {
        clearSession(r.status);
        return;
      }
      if (!r.ok) throw new Error("暂时无法连接，请稍后重试");
      const next = await r.json();
      if (!current()) return;
      apply(next);
      setError("");
    } catch (e) {
      if (current())
        setError(e instanceof Error ? e.message : "连接失败，请重试。");
    }
  }, [apply, clearSession]);
  useEffect(() => {
    void refresh();
  }, [refresh]);
  useEffect(() => {
    const timer = guest
      ? undefined
      : window.setInterval(() => void refresh(), 4000);
    const onFocus = () => void refresh();
    window.addEventListener("focus", onFocus);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", onFocus);
    };
  }, [guest, refresh]);
  const send = async (command: LiveCommand) => {
    if (sending.current) throw new Error("上一份回答仍在处理中");
    sending.current = true;
    setStreaming(undefined);
    setBusy(true);
    setError("");
    const version = sessionVersion.current;
    const current = () => mounted.current && version === sessionVersion.current;
    try {
      const r = await fetch("/functions/v1/app/api/live/command", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Atlas-Request": "1",
          Accept: "text/event-stream",
        },
        body: JSON.stringify(command),
        signal: AbortSignal.timeout(100000),
      });
      if (r.status === 401 || r.status === 403) {
        if (current()) clearSession(r.status);
        throw new Error(
          r.status === 401 ? "请先登录后再继续。" : "当前账号没有访问权限。",
        );
      }
      if (
        r.ok &&
        r.headers.get("content-type")?.includes("text/event-stream")
      ) {
        if (!r.body) throw new Error("连接中断，请核对回答状态");
        let result: LiveView | undefined;
        for await (const data of eventData(r.body)) {
          if (!current()) throw new Error("登录状态已变化。");
          const event = JSON.parse(data) as LiveStreamEvent;
          if (event.type === "feedback") setStreaming(event);
          else if (event.type === "result") {
            result = event.view;
            apply(result);
          } else if (event.type === "error") throw new Error(event.error);
        }
        if (!result) throw new Error("连接中断，请核对回答状态");
        return result;
      }
      const body = await r.json();
      if (!current()) throw new Error("登录状态已变化。");
      if (!r.ok) throw new Error(body.error || "操作未完成，请核对最新状态。");
      apply(body);
      return body as LiveView;
    } catch (e) {
      if (current())
        setError(
          e instanceof Error && e.name !== "TimeoutError"
            ? e.message
            : "连接中断，先核对状态；未确认的回答仍保留在输入框。",
        );
      // 不自动重发可能产生费用的请求。
      throw e;
    } finally {
      sending.current = false;
      if (mounted.current) {
        setBusy(false);
        setStreaming(undefined);
      }
    }
  };
  return { view, guest, error, busy, streaming, send, refresh };
}
