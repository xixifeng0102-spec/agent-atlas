import { createDemo } from "../../src/demo";
import type { Snapshot } from "../assessment";
import type {
  BackendErrorCtor,
  DbClient,
  DbQuery,
  DbResult,
} from "./sdk-types";
import type { DemoState } from "../../src/types";

export type RecordState = {
  state: DemoState;
  revision: number;
  writeVersion?: number | null;
  stamp?: string;
  grading?: { id: string; until: number };
  spec?: Snapshot;
  score?: number;
  error?: string;
};
export type Receipt = {
  payload: string;
  status: string;
  result: string | null;
};

export class LearningWriteConflict extends Error {
  readonly code = "learning_write_conflict";
  readonly status = 409;
}

const safeDbCodes = new Set([
  "database_not_configured",
  "database_credential_rejected",
]);

// 旧行的唯一可用 CAS 令牌是它自己的 updated_at，写回值必须严格晚于该令牌，
// 否则同毫秒重写会让令牌继续命中，并发写互相覆盖。
function nextStamp(stamp: string | undefined, now = Date.now()): string {
  const previous = stamp === undefined ? NaN : Date.parse(stamp);
  return new Date(
    Number.isFinite(previous) ? Math.max(now, previous + 1) : now,
  ).toISOString();
}

export class SitesStore {
  constructor(
    private db: DbClient,
    private BackendError: BackendErrorCtor,
  ) {}
  private fail(code: string, status: number): never {
    throw new this.BackendError(code, status);
  }
  private rows<T>(result: DbResult<T>): T[] {
    if (result.error)
      this.fail(
        result.error.code && safeDbCodes.has(result.error.code)
          ? result.error.code
          : "database_unavailable",
        503,
      );
    return result.data ?? [];
  }
  async get(owner: string): Promise<RecordState> {
    const rows = this.rows(
      await this.db
        .from<{
          data: string;
          write_version: number | null;
          updated_at: string;
        }>("learners")
        .select("data,write_version,updated_at")
        .eq("owner_id", owner)
        .limit(1),
    );
    // 首次读取不落库；第一个命令才创建记录，保持 GET 只读。
    if (rows.length) {
      const { data, write_version, updated_at } = rows[0];
      return {
        ...(JSON.parse(data) as RecordState),
        writeVersion: write_version,
        stamp: updated_at,
      };
    }
    return { state: createDemo("fresh"), revision: 0 };
  }
  async save(owner: string, record: RecordState): Promise<void> {
    const { writeVersion, stamp, ...data } = record;
    const write_version = (writeVersion ?? 0) + 1;
    const values = {
      data: JSON.stringify(data),
      write_version,
      updated_at: nextStamp(stamp),
    };
    const learners = this.db.from("learners");
    // 0002 的新列可空，学习者因此分三类：无记录、旧行（版本为 NULL）、已有数字版本。
    let query: DbQuery<Record<string, unknown>>;
    if (writeVersion === undefined) {
      query = learners.insertIfAbsent(
        { owner_id: owner, ...values },
        { onConflict: "owner_id" },
      );
    } else if (writeVersion === null) {
      // 缺令牌时宁可 409 让调用方重读，也不能退化成无过滤条件的整表更新。
      if (stamp === undefined) throw new LearningWriteConflict();
      query = learners
        .update(values)
        .eq("owner_id", owner)
        .eq("updated_at", stamp);
    } else {
      query = learners
        .update(values)
        .eq("owner_id", owner)
        .eq("write_version", writeVersion);
    }
    const updated = this.rows(await query.select("owner_id"));
    if (!updated.length) throw new LearningWriteConflict();
    record.writeVersion = write_version;
    record.stamp = values.updated_at;
  }
  async command(owner: string, id: string): Promise<Receipt | undefined> {
    const rows = this.rows(
      await this.db
        .from<Receipt>("commands")
        .select("payload,status,result")
        .eq("owner_id", owner)
        .eq("id", id)
        .limit(1),
    );
    return rows[0];
  }
  async claimCommand(
    owner: string,
    id: string,
    payload: string,
  ): Promise<boolean> {
    const inserted = this.rows(
      await this.db
        .from("commands")
        .insertIfAbsent(
          {
            owner_id: owner,
            id,
            payload,
            status: "processing",
            result: null,
            updated_at: new Date().toISOString(),
          },
          { onConflict: "owner_id,id" },
        )
        .select("id"),
    );
    return inserted.length === 1;
  }
  async releaseCommand(owner: string, id: string): Promise<void> {
    this.rows(
      await this.db
        .from("commands")
        .delete()
        .eq("owner_id", owner)
        .eq("id", id)
        .eq("status", "processing"),
    );
  }
  async putCommand(
    owner: string,
    id: string,
    payload: string,
    status: string,
    result?: unknown,
  ): Promise<void> {
    const resultText = result === undefined ? null : JSON.stringify(result);
    const updated_at = new Date().toISOString();
    const inserted = this.rows(
      await this.db
        .from("commands")
        .insertIfAbsent(
          {
            owner_id: owner,
            id,
            payload,
            status,
            result: resultText,
            updated_at,
          },
          { onConflict: "owner_id,id" },
        )
        .select("id"),
    );
    if (inserted.length) return;
    const updated = this.rows(
      await this.db
        .from("commands")
        .update({ status, result: resultText, updated_at })
        .eq("owner_id", owner)
        .eq("id", id)
        .select("id"),
    );
    if (!updated.length) this.fail("database_unavailable", 503);
  }
}
