import type { DbClient, DbQuery, DbResult } from "./sdk-types";

type Row = Record<string, unknown>;

function timestampKey(value: string): string {
  const milliseconds = Date.parse(value);
  if (!Number.isFinite(milliseconds)) return value;
  // Date.parse 只保留毫秒，网关回读的 timestamptz 可精确到微秒。
  const fraction = /\.(\d{4,6})/.exec(value)?.[1];
  const submillisecond = fraction?.padEnd(6, "0").slice(3) ?? "000";
  return `${milliseconds}:${submillisecond}`;
}

function sqlEquals(column: string, left: unknown, right: unknown): boolean {
  if (left == null || right == null) return false;
  if (
    (column === "updated_at" || column === "created_at") &&
    typeof left === "string" &&
    typeof right === "string"
  ) {
    return timestampKey(left) === timestampKey(right);
  }
  return left === right;
}

/** 本地开发/测试用的内存数据库，仅实现站点 SDK 的查询表面。 */
export function createMemoryDb() {
  const tables: Record<string, Row[]> = {
    learners: [],
    commands: [],
    rewards: [],
  };
  const db: DbClient = {
    from<T = Row>(table: string): DbQuery<T> {
      if (!(table in tables)) throw new Error(`invalid_table:${table}`);
      const filters: [string, unknown][] = [];
      let mode: "read" | "insert" | "update" | "delete" = "read";
      let values: Row = {};
      let conflict: string[] | undefined;
      let columns: string | undefined;
      let count = 1000;
      const query = {
        select(value: string) {
          columns = value;
          return query;
        },
        eq(key: string, value: unknown) {
          filters.push([key, value]);
          return query;
        },
        limit(value: number) {
          count = value;
          return query;
        },
        insert(value: Row) {
          mode = "insert";
          values = value;
          return query;
        },
        insertIfAbsent(value: Row, options: { onConflict: string }) {
          mode = "insert";
          values = value;
          conflict = options.onConflict.split(",");
          return query;
        },
        update(value: Row) {
          mode = "update";
          values = value;
          return query;
        },
        delete() {
          mode = "delete";
          return query;
        },
        then<R>(
          fulfilled: (result: DbResult<T>) => R,
          rejected?: (error: unknown) => R,
        ) {
          return Promise.resolve().then(() => {
            const rows = tables[table];
            const matches = (row: Row) =>
              filters.every(([key, value]) => sqlEquals(key, row[key], value));
            let result: Row[];
            if (mode === "insert") {
              if (
                conflict &&
                rows.some((row) =>
                  conflict!.every((key) => sqlEquals(key, row[key], values[key])),
                )
              )
                result = [];
              else {
                const row = { ...values };
                rows.push(row);
                result = [row];
              }
            } else {
              result = rows.filter(matches);
              if (mode === "update")
                result.forEach((row) => Object.assign(row, values));
              if (mode === "delete")
                tables[table] = rows.filter((row) => !matches(row));
            }
            result = result
              .slice(0, count)
              .map((row) =>
                columns
                  ? Object.fromEntries(
                      columns.split(",").map((key) => [key, row[key]]),
                    )
                  : { ...row },
              );
            return { data: result as T[], error: null };
          }).then(fulfilled, rejected);
        },
      };
      return query as unknown as DbQuery<T>;
    },
  };
  return { db, tables };
}
