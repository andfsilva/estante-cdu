"""Backend Flask da Estante CDU — delega a lógica para `handlers.py`."""

from __future__ import annotations

from typing import Optional

from flask import Flask, jsonify, request, send_from_directory

from ..core.lookup import PergamumPublicClient
from .handlers import EstanteHandlers, resolve_default_tsv_path, resolve_static_dir


DEFAULT_TSV_PATH = resolve_default_tsv_path()


def create_app(
    *,
    tsv_path: Optional[str] = None,
    pergamum_client: Optional[PergamumPublicClient] = None,
    load_index: bool = True,
) -> Flask:
    """Fábrica da aplicação Flask."""
    static_dir = resolve_static_dir()
    app = Flask(__name__, static_folder=static_dir, static_url_path="/static")
    app.json.ensure_ascii = False

    h = EstanteHandlers(
        tsv_path=tsv_path,
        pergamum_client=pergamum_client,
        load_index=load_index,
    )
    app.config["CATALOG_INDEX"] = h.index
    app.config["LOOKUP_SERVICE"] = h.lookup
    app.config["HANDLERS"] = h

    def _resp(pair):
        data, code = pair
        return jsonify(data), code

    @app.route("/")
    def serve_index():
        return send_from_directory(static_dir, "index.html")

    @app.get("/api/health")
    def api_health():
        return _resp(h.health())

    @app.get("/api/ladder")
    def api_ladder():
        return _resp(h.ladder())

    @app.post("/api/sort")
    def api_sort():
        return _resp(h.sort(request.get_json(silent=True) or {}))

    @app.post("/api/compare")
    def api_compare():
        return _resp(h.compare(request.get_json(silent=True) or {}))

    @app.post("/api/where")
    def api_where():
        return _resp(h.where(request.get_json(silent=True) or {}))

    @app.post("/api/acervo/lookup")
    def api_acervo_lookup():
        return _resp(h.acervo_lookup(request.get_json(silent=True) or {}))

    @app.post("/api/cart")
    def api_cart():
        return _resp(h.cart(request.get_json(silent=True) or {}))

    @app.post("/api/audit")
    def api_audit():
        return _resp(h.audit(request.get_json(silent=True) or {}))

    @app.get("/api/lessons")
    def api_lessons():
        return _resp(h.lessons())

    @app.get("/api/references")
    def api_references():
        return _resp(h.references())

    @app.get("/api/exercises/generate")
    def api_exercises_generate():
        mode = request.args.get("mode", "which_first")
        level = int(request.args.get("level", "1"))
        seed_raw = request.args.get("seed")
        seed = int(seed_raw) if seed_raw and seed_raw.isdigit() else None
        return _resp(h.exercises_generate(mode=mode, level=level, seed=seed))

    @app.post("/api/exercises/check-cart")
    def api_exercises_check_cart():
        return _resp(h.exercises_check_cart(request.get_json(silent=True) or {}))

    return app
