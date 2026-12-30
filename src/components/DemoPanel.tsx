import { Modal } from "./Modal";
import { scenarioLabels } from "../interview-data";
import type { Scenario } from "../types";
export type Fault = "normal" | "uncertain" | "paused";
export function DemoPanel({
  scenario,
  setScenario,
  fault,
  setFault,
  onReset,
  onClose,
}: {
  scenario: Scenario;
  setScenario: (s: Scenario) => void;
  fault: Fault;
  setFault: (s: Fault) => void;
  onReset: (mode: "seeded" | "fresh" | "mastered") => void;
  onClose: () => void;
}) {
  return (
    <Modal title="演示设置" onClose={onClose}>
      <p className="muted">
        本地脚本演示，不根据输入判分。进度仅保存在当前浏览器。
      </p>
      <label className="field">
        下场面试结果
        <select
          value={scenario}
          onChange={(e) => setScenario(e.target.value as Scenario)}
        >
          {Object.entries(scenarioLabels).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <label className="field">
        下次提交状态
        <select
          value={fault}
          onChange={(e) => setFault(e.target.value as Fault)}
        >
          <option value="normal">正常保存</option>
          <option value="uncertain">保存待确认</option>
          <option value="paused">服务暂停</option>
        </select>
      </label>
      <details className="small-details">
        <summary>演示参数</summary>
        <p>
          初始 3 点；非起点开启花费 1 点；首次通过奖励 2 点；第 2 题有 1
          次追问。以上均为演示值。
        </p>
      </details>
      <div className="divider" />
      <p className="small muted">载入示例会替换当前浏览器中的演示进度。</p>
      <div className="stack">
        <button onClick={() => onReset("seeded")}>载入工具调用示例</button>
        <button onClick={() => onReset("mastered")}>载入已掌握示例</button>
        <button className="text-button" onClick={() => onReset("fresh")}>
          从空白进度开始
        </button>
      </div>
    </Modal>
  );
}
