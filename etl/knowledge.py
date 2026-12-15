"""Nạp tài liệu trong thư mục knowledge/ vào kho tri thức của Platform (Hybrid RAG).

    uv run python -m etl.knowledge            # nạp tất cả
    uv run python -m etl.knowledge --dry-run  # chỉ liệt kê, không gửi
    uv run python -m etl.knowledge --console-js  # sinh ops/knowledge-upload.console.js (nạp qua Console trình duyệt)

Mỗi file .md bắt đầu bằng phần khai báo:
    ---
    type: RUNBOOK          (RUNBOOK | POSTMORTEM | INCIDENT_SUMMARY | CODE_CHUNK)
    stage: data-gate       (stage bị lỗi mà tài liệu này dành cho: extract | data-gate | load)
    title: ...
    ---
RCA của Platform chỉ tìm tài liệu cùng project và cùng stage với lượt chạy bị lỗi,
nên `stage` phải khớp đúng tên stage mà etl/pipeline.py báo khi FAILED.

Cần biến DATAOPS_OPERATOR_TOKEN (token vận hành của Platform, KHÔNG phải agent token của project:
agent token chỉ được gửi dữ liệu lượt chạy, không được ghi kho tri thức).
Gọi lại nhiều lần không sao: cùng nội dung thì Platform chỉ cập nhật, không nhân bản.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

from etl import dataops, settings

KNOWLEDGE_DIR = settings.ROOT / "knowledge"


def parse(path) -> dict:
    """Tách phần khai báo (giữa hai dòng ---) và nội dung."""
    text = path.read_text(encoding="utf-8")
    _, header, body = text.split("---", 2)
    meta = dict(line.split(":", 1) for line in header.strip().splitlines())
    meta = {key.strip(): value.strip() for key, value in meta.items()}
    return {"type": meta["type"], "stage": meta["stage"], "title": meta["title"], "content": body.strip()}


CONSOLE_JS = settings.ROOT / "ops" / "knowledge-upload.console.js"


def payload_for(doc: dict, source_uri: str) -> dict:
    return {
        "document_type": doc["type"],
        "title": doc["title"],
        "content": doc["content"],
        "source_uri": source_uri,
        "project_ref": os.environ["DATAOPS_PROJECT_REF"],
        "provider": os.environ.get("DATAOPS_PROVIDER", "github"),
        "incident_type": doc["stage"],
    }


def write_console_js(payloads: list[dict]) -> None:
    """Script dán vào Console (F12) của http://localhost:8000 khi đã đăng nhập: dùng phiên web
    thay cho token operator (bản release không truyền DATAOPS_AGENT_TOKEN vào container)."""
    CONSOLE_JS.write_text(
        "// Dán toàn bộ file này vào Console (F12) khi đang mở http://localhost:8000 và đã đăng nhập.\n"
        "// Sinh bởi: uv run python -m etl.knowledge --console-js  (không sửa tay).\n"
        "(async () => {\n  const docs = " + json.dumps(payloads, ensure_ascii=False, indent=1) + ";\n"
        "  let ok = 0;\n  for (const d of docs) {\n"
        "    const r = await fetch('/api/v1/retrieval/documents', {method: 'POST', credentials: 'same-origin',\n"
        "      headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)});\n"
        "    const t = await r.text();\n    if (r.ok) ok++;\n"
        "    console.log((r.ok ? 'OK   ' : 'FAIL ') + r.status + '  ' + d.title + (r.ok ? '' : '  ' + t.slice(0, 200)));\n  }\n"
        "  console.log('knowledge: ' + ok + '/' + docs.length + ' tài liệu');\n})();\n",
        encoding="utf-8",
    )
    print(f"đã ghi {CONSOLE_JS.relative_to(settings.ROOT).as_posix()} ({len(payloads)} tài liệu)")


def upload(doc: dict, source_uri: str) -> dict:
    payload = payload_for(doc, source_uri)
    request = urllib.request.Request(
        os.environ["DATAOPS_URL"].rstrip("/") + "/api/v1/retrieval/documents",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + os.environ["DATAOPS_OPERATOR_TOKEN"],
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--console-js", action="store_true", help="sinh script nạp qua Console trình duyệt")
    args = parser.parse_args()
    dry_run = args.dry_run
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console mặc định cp1252, không in được tiếng Việt
    dataops.load_env_file()

    files = sorted(KNOWLEDGE_DIR.rglob("*.md"))
    if args.console_js:
        payloads = []
        for path in files:
            relative = path.relative_to(settings.ROOT).as_posix()
            uri = f"https://github.com/{os.environ.get('DATAOPS_PROJECT_REF', '')}/blob/main/{relative}"
            payloads.append(payload_for(parse(path), uri))
        write_console_js(payloads)
        return 0
    failed = 0
    for path in files:
        doc = parse(path)
        relative = path.relative_to(settings.ROOT).as_posix()
        source_uri = f"https://github.com/{os.environ.get('DATAOPS_PROJECT_REF', '')}/blob/main/{relative}"
        line = f"{doc['type']:<10} stage={doc['stage']:<10} {relative}"
        if dry_run:
            print(line)
            continue
        try:
            receipt = upload(doc, source_uri)
            print(f"OK   {line} -> {receipt.get('document_id', '')[:12]}")
        except urllib.error.HTTPError as exc:
            failed += 1
            print(f"FAIL {line} -> HTTP {exc.code}: {exc.read().decode('utf-8', 'replace')[:300]}")
    print(f"knowledge: {len(files) - failed}/{len(files)} tài liệu")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
