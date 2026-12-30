import { useState } from "react";
import { RotateCcw } from "lucide-react";
import type { LiveCommand, LiveView } from "../live-types";
import { go } from "../routing";
import { Modal } from "./Modal";

export function ResetInterviewButton({
  session,
  chapter,
  disabled,
  send,
}: {
  session: string;
  chapter: string;
  disabled: boolean;
  send: (command: LiveCommand) => Promise<LiveView>;
}) {
  const [confirm, setConfirm] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [error, setError] = useState("");
  const close = () => {
    if (!resetting) setConfirm(false);
  };
  const reset = async () => {
    if (disabled || resetting) return;
    setResetting(true);
    setError("");
    try {
      await send({ type: "reset", session, id: crypto.randomUUID() });
      try {
        sessionStorage.removeItem(`agent-atlas:live-draft:${session}`);
      } catch {}
      setConfirm(false);
      go(`/interview?chapter=${chapter}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "重置未完成，请核对状态");
    } finally {
      setResetting(false);
    }
  };
  return (
    <>
      <button
        type="button"
        className="text-button reset-interview"
        disabled={disabled || resetting}
        onClick={() => {
          setError("");
          setConfirm(true);
        }}
      >
        <RotateCcw size={16} /> 重置面试
      </button>
      {confirm && (
        <Modal title="重置本次面试？" onClose={close} className="reset-dialog">
          <p>本次回答与反馈将从当前会话移除，技能点和已取得的通行资格保留。</p>
          {error && <p role="alert">{error}</p>}
          <div className="reset-actions">
            <button type="button" disabled={resetting} onClick={close}>
              取消
            </button>
            <button
              type="button"
              className="primary"
              disabled={disabled || resetting}
              onClick={() => void reset()}
            >
              {resetting ? "正在重置…" : "确认重置"}
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
