"""用虚构偏好演示检索校验和受控恢复。"""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from typing import NamedTuple


class MemoryKey(NamedTuple):
    owner: str
    project: str
    name: str


@dataclass(frozen=True)
class Memory:
    version: int
    value: str
    source_id: str
    purpose: str
    recorded_at: int
    expires_at: int


@dataclass(frozen=True)
class DeletionReceipt:
    key: MemoryKey
    status: str = "read_disabled"
    cleanup: str = "pending"


def open_deletion_ledger(path: Path, *, initialize=False) -> sqlite3.Connection:
    # 只有创建新系统时才允许新建台账，恢复必须打开独立保留的现有台账。
    mode = "rwc" if initialize else "rw"
    ledger = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    if initialize:
        ledger.execute("""
            CREATE TABLE IF NOT EXISTS deletion (
                owner TEXT NOT NULL,
                project TEXT NOT NULL,
                name TEXT NOT NULL,
                PRIMARY KEY (owner, project, name)
            )
        """)
    return ledger


class MemoryStore:
    """用内存模拟主表与快照。调用方提供已经授权的作用域。"""

    def __init__(self, ledger: sqlite3.Connection):
        self._ledger = ledger
        self._primary: dict[MemoryKey, Memory] | None = {}

    def _is_deleted(self, key: MemoryKey) -> bool:
        row = self._ledger.execute(
            "SELECT 1 FROM deletion WHERE owner = ? AND project = ? AND name = ?", key
        ).fetchone()
        return row is not None

    def write(self, key: MemoryKey, value: str, *, source_id: str, purpose: str,
              now: int, expires_at: int, confirmed: bool) -> Memory | None:
        if confirmed is not True or self._primary is None or self._is_deleted(key):
            return None
        current = self._primary.get(key)
        version = 1 if current is None else current.version + 1
        memory = Memory(version, value, source_id, purpose, now, expires_at)
        self._primary[key] = memory
        return memory

    def load(self, key: MemoryKey, *, owner: str, project: str, purpose: str,
             now: int, indexed_version: int | None = None) -> str | None:
        if self._primary is None or (key.owner, key.project) != (owner, project):
            return None
        if self._is_deleted(key):
            return None
        current = self._primary.get(key)
        if current is None or current.purpose != purpose:
            return None
        if not current.recorded_at <= now < current.expires_at:
            return None
        if indexed_version is not None and current.version != indexed_version:
            return None
        return current.value

    def delete(self, key: MemoryKey) -> DeletionReceipt:
        with self._ledger:
            self._ledger.execute("""
                INSERT INTO deletion (owner, project, name) VALUES (?, ?, ?)
                ON CONFLICT (owner, project, name) DO NOTHING
            """, key)
        if self._primary is not None:
            self._primary.pop(key, None)
        return DeletionReceipt(key)

    def backup(self) -> dict[MemoryKey, Memory]:
        if self._primary is None:
            raise RuntimeError("恢复尚未完成")
        return self._primary.copy()

    def restore(self, backup: dict[MemoryKey, Memory]) -> None:
        # 先关闭读取，在隔离状态中应用删除记录，再发布过滤后的主表。
        self._primary = None
        deleted = {
            MemoryKey(*row) for row in self._ledger.execute("SELECT owner, project, name FROM deletion")
        }
        self._primary = {key: memory for key, memory in backup.items() if key not in deleted}


def main():
    format_key = MemoryKey("alice", "review", "output_format")
    other_key = MemoryKey("alice", "survey", "output_format")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "deletions.sqlite3"
        with closing(open_deletion_ledger(path, initialize=True)) as ledger:
            store = MemoryStore(ledger)
            store.write(format_key, "Markdown", source_id="m-1", purpose="report",
                        now=1, expires_at=10, confirmed=True)
            store.write(other_key, "PDF", source_id="m-2", purpose="report",
                        now=1, expires_at=10, confirmed=True)
            backup = store.backup()
            store.write(format_key, "CSV", source_id="m-3", purpose="report",
                        now=2, expires_at=10, confirmed=True)
            old_result = store.load(format_key, owner="alice", project="review", purpose="report",
                                    now=2, indexed_version=1)
            print("更正后读取旧候选", old_result)
            receipt = store.delete(format_key)
            print("删除回执", receipt.status, receipt.cleanup)

        with closing(open_deletion_ledger(path)) as retained_ledger:
            restored = MemoryStore(retained_ledger)
            restored.restore(backup)
            old_result = restored.load(format_key, owner="alice", project="review", purpose="report",
                                       now=3, indexed_version=1)
            other_result = restored.load(other_key, owner="alice", project="survey", purpose="report",
                                          now=3, indexed_version=1)
            print("恢复后读取已删除的偏好", old_result)
            print("恢复后读取另一项目的偏好", other_result)


if __name__ == "__main__":
    main()
