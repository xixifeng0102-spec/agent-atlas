"""验收本地教学服务，也可比较两个写明为示意的响应。"""
import argparse
import json
from http.client import HTTPConnection

EXPECTED = {
    "A": (200, {"status": "verified", "answer": "对原始文件计算 SHA-256，再与发布清单比对。",
                "citation": {"source_id": "manual-a", "version": "v2"}}),
    "X": (200, {"status": "insufficient_evidence", "answer": None, "citation": None}),
    "": (400, {"status": "invalid_input"}),
}


def check(sample, status, payload):
    actual = status, payload
    if actual != EXPECTED[sample]:
        return f"{sample or '空 ID'}：实际 {actual}，预期 {EXPECTED[sample]}"
    return None


def teaching_replay(use_versioned_key):
    """重放固定的旧版缓存场景，生成两步追踪和实际候选结果。"""
    version = "v2"
    corpus = {"v1": "记录文件大小。", "v2": "对原始文件计算 SHA-256，再与发布清单比对。"}
    cache = {"A": "v1"}
    key = f"A@{version}" if use_versioned_key else "A"
    selected = cache.get(key, version)
    citation = {"source_id": "manual-a", "version": selected}
    payload = {"status": "verified", "answer": corpus[selected], "citation": citation}
    trace = {"selection": selected, "response": payload["citation"]["version"]}
    return trace, payload


def check_local(port):
    failures = []
    connection = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        for sample in EXPECTED:
            connection.request("GET", f"/review?id={sample}")
            result = connection.getresponse()
            failure = check(sample, result.status, json.loads(result.read()))
            if failure:
                failures.append(failure)
    finally:
        connection.close()
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    if args.port is None:
        old_trace, old_payload = teaching_replay(use_versioned_key=False)
        failed = check("A", 200, old_payload)
        assert failed is not None
        assert old_trace == {"selection": "v1", "response": "v1"}
        print("旧缓存追踪", old_trace)
        print("示意基线", failed)
        new_trace, new_payload = teaching_replay(use_versioned_key=True)
        assert check("A", 200, new_payload) is None
        assert new_trace == {"selection": "v2", "response": "v2"}
        print("带版本的缓存追踪", new_trace)
        unsupported = {"status": "insufficient_evidence", "answer": "无依据的猜测", "citation": None}
        assert check("X", 200, unsupported) is not None
        print("示意候选通过，无依据答案被拒绝")
    else:
        failures = check_local(args.port)
        if failures:
            raise SystemExit("\n".join(failures))
        print("本地 HTTP 三项验收通过")
