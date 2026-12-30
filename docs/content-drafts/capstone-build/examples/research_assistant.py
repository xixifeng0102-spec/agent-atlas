"""只读本地教学助手。数据、答案和出处均为虚构。"""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
from urllib.parse import parse_qs, urlsplit

SOURCES = {
    "A": ("对原始文件计算 SHA-256，再与发布清单比对。", "manual-a", "v2"),
    "B": ("抽取十条记录，人工核对标签。", "manual-b", "v1"),
}
HOME = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>资料核对练习</title><main><h1>资料核对练习</h1>
<p>用 A、B 和 X 检查有依据与缺证据的行为。</p>
<form action="/review"><label>资料 ID <input name="id" required></label>
<button>查询</button></form></main></html>"""


def review(parameters):
    choices = parameters.get("id", [])
    if len(choices) != 1 or not re.fullmatch(r"[A-Z][A-Z0-9]{0,15}", choices[0]):
        return 400, {"status": "invalid_input"}
    source = SOURCES.get(choices[0])
    if source is None:
        return 200, {"status": "insufficient_evidence", "answer": None, "citation": None}
    answer, source_id, version = source
    return 200, {"status": "verified", "answer": answer,
                 "citation": {"source_id": source_id, "version": version}}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        location = urlsplit(self.path)
        if location.path == "/":
            status, result = 200, HOME
            content_type = "text/html; charset=utf-8"
        else:
            status, body = (review(parse_qs(location.query, keep_blank_values=True))
                            if location.path == "/review"
                            else (404, {"status": "not_found"}))
            result = json.dumps(body, ensure_ascii=False)
            content_type = "application/json; charset=utf-8"
        payload = result.encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)


def self_test():
    assert review({"id": ["A"]})[1]["citation"] == {"source_id": "manual-a", "version": "v2"}
    assert review({"id": ["X"]})[1]["status"] == "insufficient_evidence"
    assert review({"id": [""]})[0] == 400
    assert review({"id": ["A", "B"]})[0] == 400
    print("通过四项查询断言")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8310)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        with HTTPServer(("127.0.0.1", args.port), Handler) as server:
            print(f"http://127.0.0.1:{server.server_port}/", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
