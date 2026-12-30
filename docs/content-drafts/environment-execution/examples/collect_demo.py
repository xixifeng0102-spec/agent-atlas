"""用临时目录验证固定输入清单和输出，全部是虚构本地材料。"""
from pathlib import Path
from tempfile import TemporaryDirectory

INPUTS = {"inspection": "inspection.txt"}


def collect(root: Path, document_id: str):
    if document_id not in INPUTS:
        raise ValueError("资料不在本次授权清单")
    source = root / "input" / INPUTS[document_id]
    lines = source.read_text(encoding="utf-8").splitlines()
    output = root / "output" / "summary.txt"
    output.write_text(f"{document_id}：{len(lines)} 行\n", encoding="utf-8")
    return output


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "input").mkdir()
        (root / "output").mkdir()
        (root / "input" / "inspection.txt").write_text("设备 A\n设备 B\n", encoding="utf-8")
        try:
            collect(root, "unknown")
        except ValueError:
            assert list((root / "output").iterdir()) == []
        else:
            raise AssertionError("应拒绝未知资料")
        result = collect(root, "inspection")
        assert result.read_text(encoding="utf-8") == "inspection：2 行\n"
        print(result.read_text(encoding="utf-8").strip())
