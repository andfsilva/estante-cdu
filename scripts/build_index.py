"""Gera e valida o índice TSV offline a partir do arquivo MARC ISO 2709 da BU/UFSC.

Uso:
    python scripts/build_index.py --marc "C:\\Users\\...\\all-edited-records.mrc.tar.xz"
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import urllib.request

# Permite executar diretamente via `python scripts/build_index.py`
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from estante_cdu.core.comparator import compare_call_numbers
from estante_cdu.core.marc import iter_marc_books
from estante_cdu.core.models import ParsedCallNumber


UFSC_MARC_URL = (
    "https://codigos.ufsc.br/bu/prepare-marc-for-publishing/-/raw/main/bib/tar/all-edited-records.mrc.tar.xz"
)

DEFAULT_MARC_CANDIDATES = [
    os.path.join(ROOT, "data", "all-edited-records.mrc.tar.xz"),
    os.path.join(os.path.expanduser("~"), "Downloads", "all-edited-records.mrc.tar.xz"),
    os.path.join(ROOT, "data", "all-edited-records.mrc"),
]


def find_default_marc() -> str:
    for cand in DEFAULT_MARC_CANDIDATES:
        if os.path.exists(cand):
            return cand
    return DEFAULT_MARC_CANDIDATES[0]


def download_marc(dest_path: str, url: str = UFSC_MARC_URL) -> str:
    """Baixa o arquivo oficial ISO 2709 de dados abertos da BU/UFSC usando apenas stdlib."""
    os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
    print(f"Baixando dados abertos da BU/UFSC:\n  {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "EstanteCDU-BU-UFSC/1.0"})
    downloaded = 0
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as resp, open(dest_path, "wb") as out:
        total = int(resp.headers.get("Content-Length") or 0)
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
            downloaded += len(chunk)
            if total > 0:
                pct = downloaded * 100.0 / total
                print(
                    f"\r  Progresso: {downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB ({pct:.0f}%)",
                    end="",
                    flush=True,
                )
    print(f"\nDownload concluído em {time.perf_counter() - t0:.1f}s: {dest_path}")
    return dest_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Constrói e verifica o índice TSV offline da Estante CDU (BU/UFSC)."
    )
    parser.add_argument(
        "--marc",
        default=find_default_marc(),
        help="Caminho para all-edited-records.mrc ou all-edited-records.mrc.tar.xz",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Baixa automaticamente o arquivo oficial all-edited-records.mrc.tar.xz da BU/UFSC antes de indexar",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(ROOT, "data", "acervo_index.tsv"),
        help="Caminho do arquivo TSV de saída",
    )
    parser.add_argument(
        "--verify-full",
        action="store_true",
        default=True,
        help="Verifica zero inversões e equivalência sort_key/comparador em todos os vizinhos",
    )
    args = parser.parse_args()

    if args.download:
        download_marc(args.marc)

    if not os.path.exists(args.marc):
        print(f"Erro: arquivo MARC não encontrado em: {args.marc}", file=sys.stderr)
        print("Dica: rode com --download para baixar automaticamente dos dados abertos da BU/UFSC.", file=sys.stderr)
        return 1

    t0 = time.perf_counter()
    print(f"Lendo em fluxo: {args.marc}")
    stats: dict[str, int] = {}
    records: list[tuple[str, str, ParsedCallNumber, str, str]] = []

    for rec in iter_marc_books(args.marc, stats=stats):
        records.append((rec.call_number.sort_key, rec.acervo, rec.call_number, rec.title, rec.author_name))

    t1 = time.perf_counter()
    print(
        f"Lidos {stats.get('total_records', 0):,} registros em {t1 - t0:.1f}s -> "
        f"{len(records):,} livros CDU incluídos ({stats.get('malformed_with_warnings', 0):,} com avisos)."
    )

    # Ordena todo o catálogo pela chave textual
    records.sort(key=lambda r: (r[0], r[1]))
    t2 = time.perf_counter()
    print(f"Ordenação completa concluída em {t2 - t1:.2f}s.")

    # Verificação exaustiva entre TODOS os pares vizinhos (0 inversões, antissimetria, equivalência)
    inversions = 0
    key_mismatches = 0
    antisym_errors = 0
    first_errors: list[str] = []

    if args.verify_full and len(records) > 1:
        for i in range(len(records) - 1):
            a_key, a_ac, a_cn, _, _ = records[i]
            b_key, b_ac, b_cn, _, _ = records[i + 1]
            res_ab = compare_call_numbers(a_cn, b_cn)
            if res_ab.order > 0:
                inversions += 1
                if len(first_errors) < 10:
                    first_errors.append(f"INVERSÃO #{i}: [{a_ac}] {a_cn.raw!r} > [{b_ac}] {b_cn.raw!r} ({res_ab.short_reason})")
            key_cmp = -1 if a_key < b_key else (1 if a_key > b_key else 0)
            if res_ab.order != key_cmp:
                key_mismatches += 1
                if len(first_errors) < 10:
                    first_errors.append(f"KEY_MISMATCH #{i}: [{a_ac}] {a_cn.raw!r} vs [{b_ac}] {b_cn.raw!r}: cmp={res_ab.order} key_cmp={key_cmp}")
            # Checar antissimetria a cada par onde as chaves diferem (e amostra geral)
            if res_ab.order != 0:
                res_ba = compare_call_numbers(b_cn, a_cn)
                if res_ba.order != -res_ab.order:
                    antisym_errors += 1
                    if len(first_errors) < 10:
                        first_errors.append(f"ANTISSIMETRIA #{i}: {a_cn.raw!r} vs {b_cn.raw!r}")

        t3 = time.perf_counter()
        print(
            f"Verificação exaustiva ({len(records) - 1:,} pares vizinhos) em {t3 - t2:.2f}s: "
            f"inversões={inversions}, divergências_chave={key_mismatches}, erros_antissimetria={antisym_errors}."
        )
        for err in first_errors:
            print("  !", err, file=sys.stderr)

    # Grava o índice TSV ordenado
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8", newline="\n") as out:
        out.write("acervo\tchamada\ttitulo\tautor\tsort_key\tavisos\n")
        for sort_key, acervo, cn, titulo, autor in records:
            warns = " ; ".join(cn.warnings).replace("\t", " ").replace("\n", " ")
            chamada = cn.display.replace("\t", " ").replace("\n", " ")
            out.write(f"{acervo}\t{chamada}\t{titulo}\t{autor}\t{sort_key}\t{warns}\n")

    t4 = time.perf_counter()
    size_mb = os.path.getsize(args.output) / (1024 * 1024)
    print(f"Índice TSV salvo em {args.output} ({size_mb:.1f} MB) em {t4 - t0:.1f}s totais.")

    if inversions > 0 or key_mismatches > 0 or antisym_errors > 0:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
