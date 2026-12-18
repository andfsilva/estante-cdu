"""Ponto de entrada universal da Estante CDU (BU/UFSC).

Funciona em Windows, Linux e macOS:
- Usa Flask quando instalado (inclusive no executável Windows empacotado);
- Quando Flask não está instalado (ou com `--stdlib`), usa o servidor HTTP nativo
  da biblioteca padrão do Python 3 — zero `pip install` necessário!
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import traceback
import webbrowser

if not getattr(sys, "frozen", False):
    ROOT = os.path.dirname(os.path.abspath(__file__))
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)


def _find_free_port(host: str, preferred_port: int) -> int:
    """Usa a porta pedida se estiver livre; caso contrário busca a próxima porta livre."""
    for candidate in range(preferred_port, preferred_port + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, candidate))
                return candidate
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def main() -> None:
    is_frozen = bool(getattr(sys, "frozen", False))

    parser = argparse.ArgumentParser(description="Inicia o servidor web da Estante CDU (BU/UFSC).")
    parser.add_argument("--host", default="127.0.0.1", help="Endereço de escuta (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Porta HTTP preferencial (padrão: 5000)")
    parser.add_argument("--debug", action="store_true", help="Ativa modo debug (quando usando Flask)")
    parser.add_argument(
        "--stdlib",
        action="store_true",
        help="Força o servidor HTTP nativo do Python (sem dependências externas)",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        dest="open_browser",
        default=is_frozen,
        help="Abre o navegador automaticamente (ativo por padrão no .exe)",
    )
    parser.add_argument(
        "--no-open",
        action="store_false",
        dest="open_browser",
        help="Não abre o navegador automaticamente",
    )
    args = parser.parse_args()

    try:
        print("============================================================")
        print("  Estante CDU — Biblioteca Universitária da UFSC (BU/UFSC)")
        print("============================================================")
        print("Carregando catálogo offline da BU/UFSC...")

        use_flask = not args.stdlib
        if use_flask:
            try:
                from estante_cdu.web.app import create_app  # noqa: WPS433
            except ImportError:
                use_flask = False

        port = _find_free_port(args.host, args.port)
        display_host = "127.0.0.1" if args.host == "0.0.0.0" else args.host
        url = f"http://{display_host}:{port}"

        if use_flask:
            app = create_app()
            idx = app.config["CATALOG_INDEX"]
            engine_label = "Flask"
        else:
            from estante_cdu.web.stdlib_server import create_stdlib_server

            server = create_stdlib_server(args.host, port)
            idx = server.estante_handlers.index  # type: ignore[attr-defined]
            engine_label = "Python stdlib (zero dependências)"

        if idx.loaded:
            print(f"Índice offline carregado: {len(idx):,} livros CDU da BU/UFSC.")
        else:
            print("Aviso: arquivo data/acervo_index.tsv não encontrado ao lado do programa.")
            print("A ferramenta funcionará normalmente no modo regras e consulta ao vivo no Pergamum.")

        print(f"Motor HTTP: {engine_label}")
        print(f"Endereço local: {url}")
        print("Mantenha esta janela aberta enquanto usar a ferramenta.")
        print("Para encerrar, feche esta janela ou pressione Ctrl+C.")
        print("------------------------------------------------------------")

        if args.open_browser:
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()

        if use_flask:
            app.run(
                host=args.host,
                port=port,
                debug=args.debug and not is_frozen,
                use_reloader=False,
                threaded=True,
            )
        else:
            try:
                server.serve_forever()
            finally:
                server.server_close()
    except KeyboardInterrupt:
        print("\nEstante CDU encerrada.")
    except Exception:
        print("\nOcorreu um erro ao iniciar a Estante CDU:")
        traceback.print_exc()
        if is_frozen:
            try:
                input("\nPressione Enter para fechar...")
            except EOFError:
                pass
        raise


if __name__ == "__main__":
    main()
