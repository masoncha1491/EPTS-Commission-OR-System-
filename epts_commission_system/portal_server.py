#!/usr/bin/env python3
import cgi
import json
import shutil
import subprocess
import sys
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parent
MASTER_SOURCE_DIR = ROOT / "source_documents" / "master_lists"
AGENT_SOURCE_DIR = ROOT / "source_documents" / "agent_statements"


def ensure_source_dirs() -> None:
    MASTER_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    AGENT_SOURCE_DIR.mkdir(parents=True, exist_ok=True)


def summarize_folder(folder: Path) -> list[dict]:
    items = []
    for path in sorted(folder.glob("*.pdf"), key=lambda item: item.name.lower()):
        stat = path.stat()
        items.append(
            {
                "name": path.name,
                "size": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    return items


def source_summary() -> dict:
    ensure_source_dirs()
    master_files = summarize_folder(MASTER_SOURCE_DIR)
    agent_files = summarize_folder(AGENT_SOURCE_DIR)
    return {
        "master_lists": master_files,
        "agent_statements": agent_files,
        "master_count": len(master_files),
        "agent_count": len(agent_files),
        "total_count": len(master_files) + len(agent_files),
    }


def get_target_folder(document_type: str) -> Path | None:
    if document_type == "master":
        return MASTER_SOURCE_DIR
    if document_type == "agent":
        return AGENT_SOURCE_DIR
    return None


class PortalHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def _json_response(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.path = "/portal_clean.html"
            return super().do_GET()
        if parsed.path == "/api/source-summary":
            self._json_response(source_summary())
            return
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/upload":
            self.handle_upload()
            return
        if parsed.path == "/api/delete":
            self.handle_delete()
            return
        if parsed.path == "/api/refresh":
            self.handle_refresh()
            return
        self._json_response({"error": "Not found"}, status=404)

    def handle_upload(self) -> None:
        ensure_source_dirs()
        form = cgi.FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": self.headers.get("Content-Type", ""),
            },
        )
        document_type = form.getfirst("document_type", "")
        target_folder = get_target_folder(document_type)
        if target_folder is None:
            self._json_response({"error": "Invalid document_type. Use 'master' or 'agent'."}, status=400)
            return

        files_field = form["files"] if "files" in form else None
        if isinstance(files_field, list):
            files_field = files_field
        elif files_field is None:
            files_field = []
        else:
            files_field = [files_field]
        if not files_field:
            self._json_response({"error": "No files uploaded."}, status=400)
            return

        saved_files = []
        for item in files_field:
            if not getattr(item, "filename", ""):
                continue
            filename = Path(item.filename).name
            if not filename.lower().endswith(".pdf"):
                continue
            target_path = target_folder / filename
            with target_path.open("wb") as handle:
                shutil.copyfileobj(item.file, handle)
            saved_files.append(filename)

        self._json_response(
            {
                "message": f"Saved {len(saved_files)} file(s).",
                "saved_files": saved_files,
                "summary": source_summary(),
            }
        )

    def handle_delete(self) -> None:
        ensure_source_dirs()
        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError:
            self._json_response({"error": "Invalid JSON body."}, status=400)
            return

        document_type = str(payload.get("document_type", ""))
        delete_all = bool(payload.get("delete_all", False))
        file_name = str(payload.get("file_name", ""))
        target_folder = get_target_folder(document_type)
        if target_folder is None:
            self._json_response({"error": "Invalid document_type. Use 'master' or 'agent'."}, status=400)
            return

        deleted_files = []
        if delete_all:
            for path in sorted(target_folder.glob("*.pdf")):
                path.unlink(missing_ok=True)
                deleted_files.append(path.name)
        else:
            if not file_name:
                self._json_response({"error": "file_name is required when delete_all is false."}, status=400)
                return
            target_path = (target_folder / Path(file_name).name).resolve()
            if target_path.parent != target_folder.resolve():
                self._json_response({"error": "Invalid file name."}, status=400)
                return
            if not target_path.exists():
                self._json_response({"error": "File not found."}, status=404)
                return
            target_path.unlink()
            deleted_files.append(target_path.name)

        self._json_response(
            {
                "message": f"Deleted {len(deleted_files)} file(s).",
                "deleted_files": deleted_files,
                "summary": source_summary(),
            }
        )

    def handle_refresh(self) -> None:
        command = [sys.executable, str(ROOT / "refresh_epts_html_system.py")]
        result = subprocess.run(command, capture_output=True, text=True)
        payload = {
          "ok": result.returncode == 0,
          "stdout": result.stdout.strip(),
          "stderr": result.stderr.strip(),
          "summary": source_summary(),
        }
        self._json_response(payload, status=200 if result.returncode == 0 else 500)

    def log_message(self, format, *args):
        return super().log_message(format, *args)


def main() -> int:
    ensure_source_dirs()
    port = 8000
    server = ThreadingHTTPServer(("0.0.0.0", port), PortalHandler)
    print(f"EPTS portal server running at http://localhost:{port}/")
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
