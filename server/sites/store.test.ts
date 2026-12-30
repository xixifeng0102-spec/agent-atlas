import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LearningWriteConflict, SitesStore } from "./store";
import { createMemoryDb } from "./memory-db";
import { createDemo } from "../../src/demo";

class TestBackendError extends Error {
  constructor(
    public code: string,
    public status: number,
  ) {
    super(code);
  }
}

const OWNER = "owner-legacy";
// 0002 只新增可空列：老行的 write_version 为 NULL，updated_at 是网关回读的原文形状。
const LEGACY_STAMP = "2026-11-20T06:30:38.468+00:00";
const LEGACY_MS = Date.parse(LEGACY_STAMP);

type LegacyPayload = {
  state: ReturnType<typeof createDemo>;
  revision: number;
  score: number;
  grading: { id: string; until: number };
  unmodeledField: { kept: string };
};
function legacyPayload(): LegacyPayload {
  const state = createDemo("fresh");
  state.balance = 4;
  state.progress["llm-foundations"] = "mastered";
  state.rewards = ["llm-foundations"];
  state.read = ["content/llm-foundations/README.md"];
  return {
    state,
    revision: 7,
    score: 83,
    grading: { id: "grading-before-0002", until: LEGACY_MS },
    unmodeledField: { kept: "迁移前写入的未知字段" },
  };
}

function harness(rows: Record<string, unknown>[] = []) {
  const { db, tables } = createMemoryDb();
  rows.forEach((row) => tables.learners.push({ ...row }));
  return { db, tables, store: new SitesStore(db, TestBackendError) };
}
const legacyRow = () => ({
  owner_id: OWNER,
  data: JSON.stringify(legacyPayload()),
  write_version: null,
  updated_at: LEGACY_STAMP,
});
const versionedRow = (
  write_version: number,
  updated_at = new Date(LEGACY_MS + 1000).toISOString(),
) => ({
  owner_id: OWNER,
  data: JSON.stringify(legacyPayload()),
  write_version,
  updated_at,
});

async function settle(write: Promise<void>): Promise<"updated" | "conflict"> {
  try {
    await write;
    return "updated";
  } catch (error) {
    expect(error).toBeInstanceOf(LearningWriteConflict);
    return "conflict";
  }
}
// 最坏顺序：所有读取都命中同一快照，之后才一起发起写入。
async function concurrentSaves(store: SitesStore, count: number) {
  const records = await Promise.all(
    Array.from({ length: count }, () => store.get(OWNER)),
  );
  return Promise.all(
    records.map((record, index) => {
      record.state = { ...record.state, balance: 100 + index };
      return settle(store.save(OWNER, record));
    }),
  );
}
const updated = (outcomes: string[]) =>
  outcomes.filter((outcome) => outcome === "updated").length;
const savedPayload = (row: Record<string, unknown>) =>
  JSON.parse(row.data as string) as LegacyPayload;

describe("SitesStore 写版本 CAS", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("替身按 SQL 语义过滤：空值条件永不命中，时间按时刻比较", async () => {
    const { db, tables } = harness([legacyRow()]);
    const before = structuredClone(tables.learners[0]);
    const nullEq = await db
      .from("learners")
      .update({ write_version: 1 })
      .eq("owner_id", OWNER)
      .eq("write_version", null)
      .select("owner_id");
    expect(nullEq.data).toEqual([]);
    expect(tables.learners[0]).toEqual(before);
    const instantEq = await db
      .from("learners")
      .select("owner_id")
      .eq("updated_at", new Date(LEGACY_MS).toISOString())
      .limit(1);
    expect(instantEq.data).toEqual([{ owner_id: OWNER }]);
  });

  it("替身区分同一毫秒内的不同时刻", async () => {
    const { db } = harness([
      { ...legacyRow(), updated_at: "2026-11-20T06:30:38.468123+00:00" },
    ]);
    const sameInstant = await db
      .from("learners")
      .select("owner_id")
      .eq("updated_at", "2026-11-20T07:30:38.468123+01:00");
    const differentInstant = await db
      .from("learners")
      .select("owner_id")
      .eq("updated_at", "2026-11-20T06:30:38.468124Z");
    expect(sameInstant.data).toEqual([{ owner_id: OWNER }]);
    expect(differentInstant.data).toEqual([]);
  });

  it("替身按原文比较碰巧像时间戳的文本字段", async () => {
    const { db } = harness([{ ...legacyRow(), owner_id: LEGACY_STAMP }]);
    const result = await db
      .from("learners")
      .select("owner_id")
      .eq("owner_id", new Date(LEGACY_MS).toISOString());
    expect(result.data).toEqual([]);
  });

  it("读取区分无记录、旧记录与数字版本三种状态", async () => {
    const empty = harness();
    const fresh = await empty.store.get(OWNER);
    expect(fresh.writeVersion).toBeUndefined();
    expect(fresh.stamp).toBeUndefined();
    expect(fresh.revision).toBe(0);
    expect(empty.tables.learners).toHaveLength(0);

    const legacy = harness([legacyRow()]);
    const legacyRecord = await legacy.store.get(OWNER);
    expect(legacyRecord.writeVersion).toBeNull();
    expect(legacyRecord.stamp).toBe(LEGACY_STAMP);
    expect(legacyRecord.revision).toBe(7);
    expect(legacyRecord).toMatchObject({
      unmodeledField: { kept: "迁移前写入的未知字段" },
    });

    const versioned = harness([versionedRow(3)]);
    const versionedRecord = await versioned.store.get(OWNER);
    expect(versionedRecord.writeVersion).toBe(3);
    expect(versionedRecord.stamp).toBe(versionedRow(3).updated_at);
  });

  it("无记录首次写入靠唯一键保证恰好一次成功", async () => {
    vi.setSystemTime(LEGACY_MS + 60_000);
    const { store, tables } = harness();
    const outcomes = await concurrentSaves(store, 4);
    expect(outcomes).toEqual(["updated", "conflict", "conflict", "conflict"]);
    expect(tables.learners).toHaveLength(1);
    expect(tables.learners[0].write_version).toBe(1);
  });

  it("旧记录首次更新按 updated_at 匹配并写入版本 1", async () => {
    vi.setSystemTime(LEGACY_MS + 60_000);
    const { store, tables } = harness([legacyRow()]);
    const record = await store.get(OWNER);
    await store.save(OWNER, record);
    const row = tables.learners[0];
    expect(tables.learners).toHaveLength(1);
    expect(row.owner_id).toBe(OWNER);
    expect(row.write_version).toBe(1);
    expect(Date.parse(row.updated_at as string)).toBe(LEGACY_MS + 60_000);
    expect(savedPayload(row).revision).toBe(7);
  });

  it("同一毫秒的两笔旧记录写入只有一笔成功", async () => {
    vi.setSystemTime(LEGACY_MS);
    const { store, tables } = harness([legacyRow()]);
    const outcomes = await concurrentSaves(store, 2);
    expect(outcomes).toEqual(["updated", "conflict"]);
    const row = tables.learners[0];
    expect(updated(outcomes)).toBe(1);
    expect(row.write_version).toBe(1);
    // 写入令牌必须严格前移，否则旧 updated_at 会继续命中同一行。
    expect(Date.parse(row.updated_at as string)).toBe(LEGACY_MS + 1);
    expect(savedPayload(row).state.balance).toBe(100);
  });

  it("同一毫秒的两笔数字版本写入只有一笔成功", async () => {
    vi.setSystemTime(LEGACY_MS);
    const { store, tables } = harness([
      versionedRow(4, new Date(LEGACY_MS).toISOString()),
    ]);
    const outcomes = await concurrentSaves(store, 2);
    expect(updated(outcomes)).toBe(1);
    expect([...outcomes].sort()).toEqual(["conflict", "updated"]);
    const row = tables.learners[0];
    expect(row.write_version).toBe(5);
    expect(Date.parse(row.updated_at as string)).toBe(LEGACY_MS + 1);
  });

  it("陈旧写入被拒绝，行内容保持不变", async () => {
    vi.setSystemTime(LEGACY_MS + 60_000);
    const { store, tables } = harness([legacyRow()]);
    const stale = await store.get(OWNER);
    await store.save(OWNER, stale);
    const afterFirst = structuredClone(tables.learners[0]);

    const next = await store.get(OWNER);
    next.state = { ...next.state, balance: 9 };
    await store.save(OWNER, next);
    const afterSecond = structuredClone(tables.learners[0]);

    stale.state = { ...stale.state, balance: 1 };
    await expect(store.save(OWNER, stale)).rejects.toBeInstanceOf(
      LearningWriteConflict,
    );
    expect(tables.learners).toHaveLength(1);
    expect(tables.learners[0]).toEqual(afterSecond);
    expect(afterFirst.write_version).toBe(1);
    expect(afterSecond.write_version).toBe(2);
    expect(Date.parse(afterSecond.updated_at as string)).toBeGreaterThan(
      Date.parse(afterFirst.updated_at as string),
    );
    expect(savedPayload(afterSecond).state.balance).toBe(9);
  });

  it("旧记录字段在迁移写入后完整保留，内部令牌不落库", async () => {
    vi.setSystemTime(LEGACY_MS + 60_000);
    const { store, tables } = harness([legacyRow()]);
    const payload = legacyPayload();
    const record = await store.get(OWNER);
    record.state = { ...record.state, balance: 3 };
    await store.save(OWNER, record);

    const saved = savedPayload(tables.learners[0]);
    expect(Object.keys(saved).sort()).toEqual(Object.keys(payload).sort());
    expect(saved.revision).toBe(payload.revision);
    expect(saved.score).toBe(payload.score);
    expect(saved.grading).toEqual(payload.grading);
    expect(saved.unmodeledField).toEqual(payload.unmodeledField);
    expect(saved.state.progress).toEqual(payload.state.progress);
    expect(saved.state.rewards).toEqual(payload.state.rewards);
    expect(saved.state.read).toEqual(payload.state.read);
    expect(saved.state.balance).toBe(3);
    expect(saved).not.toHaveProperty("writeVersion");
    expect(saved).not.toHaveProperty("stamp");
  });

  it("冲突方重读后可以正常写入", async () => {
    vi.setSystemTime(LEGACY_MS);
    const { store, tables } = harness([legacyRow()]);
    const records = await Promise.all([store.get(OWNER), store.get(OWNER)]);
    records.forEach((record, index) => {
      record.state = { ...record.state, balance: 100 + index };
    });
    const outcomes = await Promise.all(
      records.map((record) => settle(store.save(OWNER, record))),
    );
    expect(updated(outcomes)).toBe(1);
    expect(outcomes[1]).toBe("conflict");
    expect(records[1].writeVersion).toBeNull();

    const retried = await store.get(OWNER);
    retried.state = { ...retried.state, balance: 33 };
    await store.save(OWNER, retried);
    const row = tables.learners[0];
    expect(row.write_version).toBe(2);
    expect(savedPayload(row).state.balance).toBe(33);
    expect(Date.parse(row.updated_at as string)).toBe(LEGACY_MS + 2);
  });

  it("同一记录连续写入时 updated_at 严格递增", async () => {
    vi.setSystemTime(LEGACY_MS);
    const { store, tables } = harness([legacyRow()]);
    const record = await store.get(OWNER);
    const stamps = [LEGACY_MS];
    for (let index = 0; index < 3; index++) {
      await store.save(OWNER, record);
      stamps.push(Date.parse(tables.learners[0].updated_at as string));
      expect(record.writeVersion).toBe(index + 1);
    }
    expect(stamps).toEqual([
      LEGACY_MS,
      LEGACY_MS + 1,
      LEGACY_MS + 2,
      LEGACY_MS + 3,
    ]);
  });

  it("旧记录缺少 updated_at 令牌时拒绝写入，不做无条件覆盖", async () => {
    vi.setSystemTime(LEGACY_MS + 60_000);
    const { store, tables } = harness([legacyRow()]);
    const record = await store.get(OWNER);
    expect(record.writeVersion).toBeNull();
    delete record.stamp;
    const before = structuredClone(tables.learners[0]);
    await expect(store.save(OWNER, record)).rejects.toBeInstanceOf(
      LearningWriteConflict,
    );
    expect(tables.learners).toHaveLength(1);
    expect(tables.learners[0]).toEqual(before);
  });
});
