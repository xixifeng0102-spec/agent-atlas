import { DatabaseSync } from "node:sqlite";
import { createDemo } from "../src/demo";
import type { DemoState } from "../src/types";
import type { Snapshot } from "./rubric";

export type RecordState = {
  state: DemoState;
  revision: number;
  spec?: Snapshot;
  score?: number;
  error?: string;
};
export class Store {
  db: DatabaseSync;
  constructor(
    path: string,
    private initialMode: "fresh" | "seeded" = "fresh",
  ) {
    this.db = new DatabaseSync(path);
    this.db.exec(`PRAGMA journal_mode=WAL; PRAGMA busy_timeout=5000;
      CREATE TABLE IF NOT EXISTS learners (owner TEXT PRIMARY KEY, data TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS commands (owner TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL, status TEXT NOT NULL, result TEXT, PRIMARY KEY(owner,id));
      CREATE TABLE IF NOT EXISTS rewards (owner TEXT NOT NULL, chapter TEXT NOT NULL, PRIMARY KEY(owner,chapter));`);
  }
  get(owner: string): RecordState {
    const row = this.db
      .prepare("SELECT data FROM learners WHERE owner=?")
      .get(owner) as { data: string } | undefined;
    if (row) return JSON.parse(row.data);
    const record = { state: createDemo(this.initialMode), revision: 0 };
    this.save(owner, record);
    return record;
  }
  save(owner: string, record: RecordState) {
    this.db
      .prepare(
        "INSERT INTO learners VALUES (?,?) ON CONFLICT(owner) DO UPDATE SET data=excluded.data",
      )
      .run(owner, JSON.stringify(record));
  }
  command(owner: string, id: string) {
    return this.db
      .prepare("SELECT * FROM commands WHERE owner=? AND id=?")
      .get(owner, id) as
      { payload: string; status: string; result: string | null } | undefined;
  }
  putCommand(
    owner: string,
    id: string,
    payload: string,
    status: string,
    result?: unknown,
  ) {
    this.db
      .prepare(
        "INSERT INTO commands VALUES (?,?,?,?,?) ON CONFLICT(owner,id) DO UPDATE SET status=excluded.status,result=excluded.result",
      )
      .run(
        owner,
        id,
        payload,
        status,
        result === undefined ? null : JSON.stringify(result),
      );
  }
  reward(owner: string, chapter: string) {
    return (
      Number(
        this.db
          .prepare("INSERT OR IGNORE INTO rewards VALUES (?,?)")
          .run(owner, chapter).changes,
      ) === 1
    );
  }
  transaction<T>(fn: () => T): T {
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const value = fn();
      this.db.exec("COMMIT");
      return value;
    } catch (error) {
      this.db.exec("ROLLBACK");
      throw error;
    }
  }
  close() {
    this.db.close();
  }
}
