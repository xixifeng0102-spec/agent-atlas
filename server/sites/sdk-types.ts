export type DbResult<T> = { data: T[] | null; error: { code?: string; message?: string; status?: number } | null };
export type DbQuery<T> = PromiseLike<DbResult<T>> & {
  select(columns: string): DbQuery<T>;
  eq(column: string, value: unknown): DbQuery<T>;
  limit(count: number): DbQuery<T>;
  insert(values: Record<string, unknown>): DbQuery<T>;
  insertIfAbsent(
    values: Record<string, unknown>,
    options: { onConflict: string },
  ): DbQuery<T>;
  update(values: Record<string, unknown>): DbQuery<T>;
  delete(): DbQuery<T>;
};
export type DbClient = {
  from<T = Record<string, unknown>>(table: string): DbQuery<T>;
};
export type BackendErrorCtor = new (code: string, status: number) => Error & {
  code: string;
  status: number;
};
export type SiteUser = { id: string; name?: string; picture?: string };
export type SiteContext = { request: Request; user?: SiteUser | null; requestId?: string };
export type EnvReader = { get(name: string): string | undefined };