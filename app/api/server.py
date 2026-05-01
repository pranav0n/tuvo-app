from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.api.store import TuvoStore


ROOT = Path(__file__).resolve().parents[2]
STATIC_DIR = ROOT / "app" / "static"


class TuvoRequestHandler(BaseHTTPRequestHandler):
    store = TuvoStore()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/status":
            self._send_json(self.store.status())
            return
        if parsed.path == "/api/onboarding/prompts":
            self._send_json({"prompts": self.store.prompts()})
            return
        if parsed.path == "/api/history":
            self._send_json(self.store.history())
            return

        self._serve_static(parsed.path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = self._read_json()
            if parsed.path == "/api/onboarding/submit":
                self._send_json(self.store.submit_onboarding(payload), HTTPStatus.CREATED)
                return
            if parsed.path == "/api/translate":
                self._send_json(self.store.translate(payload), HTTPStatus.CREATED)
                return
            if parsed.path == "/api/feedback":
                self._send_json(self.store.submit_feedback(payload), HTTPStatus.CREATED)
                return
        except ValueError as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        self._send_json({"error": "Route not found"}, HTTPStatus.NOT_FOUND)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("content-length", "0"))
        if length == 0:
            return {}
        try:
            body = self.rfile.read(length).decode("utf-8")
            payload = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ValueError("Request body must be valid JSON") from exc
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object")
        return payload

    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        encoded = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def _serve_static(self, path: str) -> None:
        requested = "index.html" if path in {"", "/"} else path.lstrip("/")
        file_path = (STATIC_DIR / requested).resolve()
        if STATIC_DIR not in file_path.parents and file_path != STATIC_DIR:
            self._send_json({"error": "Invalid path"}, HTTPStatus.BAD_REQUEST)
            return
        if not file_path.exists() or not file_path.is_file():
            file_path = STATIC_DIR / "index.html"

        content = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", self._content_type(file_path))
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    @staticmethod
    def _content_type(file_path: Path) -> str:
        if file_path.suffix == ".css":
            return "text/css; charset=utf-8"
        if file_path.suffix == ".js":
            return "text/javascript; charset=utf-8"
        if file_path.suffix == ".svg":
            return "image/svg+xml"
        return "text/html; charset=utf-8"


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), TuvoRequestHandler)
    print(f"Tuvo is running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
