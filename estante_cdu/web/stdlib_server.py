"""Servidor HTTP multithread 100% Python stdlib (zero dependências externas).

Permite rodar a Estante CDU em qualquer distribuição Linux, macOS ou Windows
usando apenas o Python 3 já instalado no sistema — sem Flask, sem pip e sem internet.
"""

from __future__ import annotations

import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional
from urllib.parse import parse_qs, unquote, urlparse

from ..core.lookup import PergamumPublicClient
from .handlers import EstanteHandlers, resolve_static_dir


mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("application/javascript; charset=utf-8", ".js")
mimetypes.add_type("text/css; charset=utf-8", ".css")


def create_stdlib_server(
    host: str,
    port: int,
    *,
    tsv_path: Optional[str] = None,
    pergamum_client: Optional[PergamumPublicClient] = None,
    load_index: bool = True,
    quiet: bool = False,
) -> ThreadingHTTPServer:
    """Cria uma instância ThreadingHTTPServer pronta para servir a Estante CDU."""
    handlers = EstanteHandlers(
        tsv_path=tsv_path,
        pergamum_client=pergamum_client,
        load_index=load_index,
    )
    static_dir = os.path.realpath(resolve_static_dir())

    class EstanteRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            if not quiet:
                super().log_message(format, *args)

        def _send_json(self, payload: dict, status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_static(self, rel_path: str) -> None:
            clean_rel = os.path.normpath(unquote(rel_path)).lstrip("/\\")
            full = os.path.realpath(os.path.join(static_dir, clean_rel))
            # Proteção contra path traversal
            if not full.startswith(static_dir) or not os.path.isfile(full):
                self._send_json({"error": "Arquivo não encontrado."}, 404)
                return
            mime, _ = mimetypes.guess_type(full)
            if not mime:
                mime = "application/octet-stream"
            if mime.startswith("text/") or mime == "application/javascript":
                if "charset=" not in mime:
                    mime += "; charset=utf-8"
            with open(full, "rb") as f:
                data = f.read()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict:
            length_hdr = self.headers.get("Content-Length")
            if not length_hdr:
                return {}
            try:
                length = int(length_hdr)
            except ValueError:
                return {}
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8", errors="replace"))
                return parsed if isinstance(parsed, dict) else {}
            except json.JSONDecodeError:
                return {}

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)

            if path == "/" or path == "/index.html":
                self._send_static("index.html")
                return
            if path.startswith("/static/"):
                self._send_static(path[len("/static/") :])
                return
            if path == "/api/health":
                self._send_json(*handlers.health())
                return
            if path == "/api/ladder":
                self._send_json(*handlers.ladder())
                return
            if path == "/api/lessons":
                self._send_json(*handlers.lessons())
                return
            if path == "/api/references":
                self._send_json(*handlers.references())
                return
            if path == "/api/exercises/generate":
                mode = (query.get("mode") or ["which_first"])[0]
                level_raw = (query.get("level") or ["1"])[0]
                seed_raw = (query.get("seed") or [None])[0]
                try:
                    level = int(level_raw)
                except ValueError:
                    level = 1
                seed = int(seed_raw) if seed_raw and str(seed_raw).isdigit() else None
                self._send_json(*handlers.exercises_generate(mode=mode, level=level, seed=seed))
                return

            self._send_json({"error": f"Rota não encontrada: {path}"}, 404)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            body = self._read_json_body()

            if path == "/api/sort":
                self._send_json(*handlers.sort(body))
                return
            if path == "/api/compare":
                self._send_json(*handlers.compare(body))
                return
            if path == "/api/where":
                self._send_json(*handlers.where(body))
                return
            if path == "/api/acervo/lookup":
                self._send_json(*handlers.acervo_lookup(body))
                return
            if path == "/api/cart":
                self._send_json(*handlers.cart(body))
                return
            if path == "/api/audit":
                self._send_json(*handlers.audit(body))
                return
            if path == "/api/exercises/check-cart":
                self._send_json(*handlers.exercises_check_cart(body))
                return

            self._send_json({"error": f"Rota não encontrada: {path}"}, 404)

    server = ThreadingHTTPServer((host, port), EstanteRequestHandler)
    server.estante_handlers = handlers  # type: ignore[attr-defined]
    return server
