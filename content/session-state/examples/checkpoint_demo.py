"""使用临时 SQLite 的教学例子，身份是测试预设值。"""

from contextlib import closing
import json
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory


LEGACY_WORKFLOW_VERSION = "review-v3"
SUPPORTED_WORKFLOW_VERSION = "review-v3"


class CheckpointError(ValueError):
    """快照本身或恢复所需的记录存在问题。"""


class MissingArtifacts(CheckpointError):
    """阶段已知，需补齐此会话的产物后才能继续。"""

    def __init__(self, scope, phase, missing_ids):
        self.phase = phase
        self.missing_ids = missing_ids
        super().__init__(f"{scope} 恢复阻塞，阶段 {phase} 缺少产物：{', '.join(missing_ids)}")


def create_schema(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS checkpoint (
            owner TEXT, session TEXT, data TEXT, PRIMARY KEY (owner, session)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS artifact (
            owner TEXT, session TEXT, id TEXT, PRIMARY KEY (owner, session, id)
        )
    """)


def read_snapshot(serialized, scope):
    try:
        data = json.loads(serialized)
    except (json.JSONDecodeError, TypeError, UnicodeDecodeError):
        raise CheckpointError(f"{scope} 的快照无法解析为 JSON") from None
    if not isinstance(data, dict):
        raise CheckpointError(f"{scope} 的快照须为 JSON 对象")

    version = data.get("version")
    if type(version) is not int or version not in (1, 2):
        raise CheckpointError(f"{scope} 的快照格式版本缺失或不受支持")
    if version == 1:
        if "step" not in data:
            raise CheckpointError(f"{scope} 的版本 1 快照缺少 step")
        step = data.pop("step")
        if "phase" in data and data["phase"] != step:
            raise CheckpointError(f"{scope} 的 step 与 phase 冲突")
        data["phase"] = step
        data["version"] = 2

    if data.get("phase") not in ("waiting", "waiting_review", "done"):
        raise CheckpointError(f"{scope} 的 phase 缺失或无效")
    # 最早的示例只运行 review-v3，部分旧快照没有写入工作流版本。
    if data.get("workflow_version", LEGACY_WORKFLOW_VERSION) != SUPPORTED_WORKFLOW_VERSION:
        raise CheckpointError(f"{scope} 的 workflow_version 不受当前执行器支持")
    return data


def restore(db, owner, session):
    """调用方先确定身份范围。范围内无记录时返回 None。"""
    row = db.execute(
        "SELECT data FROM checkpoint WHERE owner=? AND session=?", (owner, session)
    ).fetchone()
    if row is None:
        return None

    scope = f"{owner}/{session}"
    data = read_snapshot(row[0], scope)
    artifact_ids = data.get("artifact_ids", [])
    if not isinstance(artifact_ids, list) or any(
        not isinstance(artifact_id, str) or not artifact_id.strip() for artifact_id in artifact_ids
    ):
        raise CheckpointError(f"{scope} 的 artifact_ids 须为非空字符串的列表")
    if artifact_ids:
        available = {
            artifact_id for (artifact_id,) in db.execute(
                "SELECT id FROM artifact WHERE owner=? AND session=?", (owner, session)
            )
        }
        missing_ids = tuple(artifact_id for artifact_id in artifact_ids if artifact_id not in available)
        if missing_ids:
            raise MissingArtifacts(scope, data["phase"], missing_ids)
    return data


def main():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "review.sqlite"
        records = [
            ("alice", "review", {
                "version": 1, "step": "waiting_review", "workflow_version": "review-v3",
                "artifact_ids": ["list-7"], "pending": ["paper-007"],
                "approval": {"revision": 2, "state": "awaiting_review"},
            }),
            ("bo", "review", {"version": 2, "phase": "done", "workflow_version": "review-v3"}),
            ("alice", "unsupported", {"version": 9, "phase": "waiting_review"}),
            ("alice", "other-workflow", {
                "version": 2, "phase": "waiting_review", "workflow_version": "review-v4",
            }),
            ("alice", "missing-artifact", {
                "version": 2, "phase": "waiting_review", "workflow_version": "review-v3",
                "artifact_ids": ["list-7"],
            }),
        ]
        with closing(connect(path)) as db, db:
            create_schema(db)
            db.executemany(
                "INSERT INTO checkpoint VALUES (?,?,?)",
                ((owner, session, json.dumps(data)) for owner, session, data in records),
            )
            db.execute("INSERT INTO artifact VALUES (?,?,?)", ("alice", "review", "list-7"))
        with closing(connect(path)) as db:
            for owner, session in (
                ("alice", "review"), ("bo", "review"), ("bo", "missing-artifact"),
                ("alice", "unknown"), ("alice", "unsupported"),
                ("alice", "other-workflow"), ("alice", "missing-artifact"),
            ):
                try:
                    data = restore(db, owner, session)
                except CheckpointError as error:
                    print(error)
                else:
                    print(f"{owner}/{session}：{data}")


if __name__ == "__main__":
    main()
