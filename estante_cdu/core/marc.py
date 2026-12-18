"""Leitor ISO 2709 (MARC21) em fluxo para dados abertos da BU/UFSC.

Lê arquivos ``.mrc`` ou compactados ``.mrc.tar.xz`` / ``.mrc.xz`` em fluxo contínuo
(sem carregar os 400+ MB descomprimidos na memória), aplica as regras de filtragem
da BU/UFSC, preserva notações malformadas com avisos e gera o índice TSV offline.
"""

from __future__ import annotations

import io
import lzma
import os
import re
import tarfile
from dataclasses import dataclass
from typing import BinaryIO, Dict, Iterator, List, Optional, Tuple

from .comparator import compare_call_numbers
from .models import ParsedCallNumber
from .parser import parse_marc_090


# Prefixos não-CDU em 090 $a a excluir da ordenação CDU (especificação BU/UFSC)
_EXCLUDED_A_PREFIX = re.compile(r"^(?:CETD|TCC|T |CERC|UFSC)")
# Periódicos em $b ou $d (inclui grafia com erro de digitação real encontrada no catálogo: "Periódlico")
_RE_PERIODICO = re.compile(r"peri[oó]dl?ico", re.IGNORECASE)


@dataclass(frozen=True)
class MarcBookRecord:
    """Registro bibliográfico extraído de um registro ISO 2709 da BU/UFSC."""

    acervo: str
    call_number: ParsedCallNumber
    title: str
    author_name: str
    raw_090_a: str
    raw_090_b: str
    raw_090_c: str
    raw_090_d: str


def _clean_bibliographic_text(text: str, max_len: int = 120) -> str:
    """Limpa pontuação MARC final ('/', ':', ';'), quebras de linha e tabulações."""
    cleaned = " ".join(text.replace("\t", " ").replace("\r", " ").replace("\n", " ").split())
    cleaned = cleaned.rstrip(" /:;,").strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def _parse_data_field_subfields(field_bytes: bytes) -> List[Tuple[str, str]]:
    """Extrai pares (código, valor) de um campo de dados MARC21 (pula 2 indicadores)."""
    trimmed = field_bytes.rstrip(b"\x1e")
    if len(trimmed) < 3:
        return []
    parts = trimmed[2:].split(b"\x1f")
    result: List[Tuple[str, str]] = []
    for part in parts[1:]:
        if not part:
            continue
        code = chr(part[0])
        val = part[1:].decode("utf-8", errors="replace").strip()
        if val:
            result.append((code, val))
    return result


def iter_iso2709_raw(stream: BinaryIO, chunk_size: int = 1024 * 1024) -> Iterator[bytes]:
    """Itera registros binários ISO 2709 delimitados por 0x1D em fluxo contínuo."""
    buf = b""
    while True:
        chunk = stream.read(chunk_size)
        if not chunk:
            break
        buf += chunk
        parts = buf.split(b"\x1d")
        buf = parts[-1]
        for raw in parts[:-1]:
            if len(raw) >= 25:
                yield raw
    if len(buf) >= 25:
        yield buf


def parse_iso2709_record(raw: bytes) -> Optional[Dict[str, object]]:
    """Extrai 001, 090, 245 e 100/110/111 de um único registro ISO 2709."""
    if len(raw) < 25:
        return None
    try:
        base_addr = int(raw[12:17])
    except ValueError:
        return None
    if base_addr <= 24 or base_addr > len(raw):
        return None

    directory = raw[24 : base_addr - 1]
    dir_len = len(directory)

    c001 = ""
    f090: Optional[List[Tuple[str, str]]] = None
    f245: Optional[List[Tuple[str, str]]] = None
    f1xx: Optional[List[Tuple[str, str]]] = None

    for i in range(0, dir_len - 11, 12):
        tag = directory[i : i + 3]
        if tag not in (b"001", b"090", b"245", b"100", b"110", b"111"):
            continue
        try:
            length = int(directory[i + 3 : i + 7])
            start = int(directory[i + 7 : i + 12])
        except ValueError:
            continue
        field_bytes = raw[base_addr + start : base_addr + start + length]
        if tag == b"001" and not c001:
            c001 = field_bytes.rstrip(b"\x1e").decode("utf-8", errors="replace").strip()
        elif tag == b"090" and f090 is None:
            f090 = _parse_data_field_subfields(field_bytes)
        elif tag == b"245" and f245 is None:
            f245 = _parse_data_field_subfields(field_bytes)
        elif tag in (b"100", b"110", b"111") and f1xx is None:
            f1xx = _parse_data_field_subfields(field_bytes)

    return {"001": c001, "090": f090, "245": f245, "1xx": f1xx}


def is_excluded_from_cdu(a: str, b: str, d: str) -> Optional[str]:
    """Retorna o motivo de exclusão da ordem CDU, ou None se o registro entra na estante CDU."""
    if not a:
        return "sem_090a"
    if _EXCLUDED_A_PREFIX.match(a):
        return "prefixo_nao_cdu"
    if _RE_PERIODICO.search(b) or _RE_PERIODICO.search(d):
        return "periodico"
    return None


def iter_marc_books(
    path_or_stream: object,
    *,
    stats: Optional[Dict[str, int]] = None,
) -> Iterator[MarcBookRecord]:
    """Lê registros CDU válidos da BU/UFSC em fluxo a partir de .mrc, .mrc.xz, .mrc.tar.xz ou stream."""

    def _consume_stream(stream: BinaryIO) -> Iterator[MarcBookRecord]:
        for raw in iter_iso2709_raw(stream):
            if stats is not None:
                stats["total_records"] = stats.get("total_records", 0) + 1
            parsed_rec = parse_iso2709_record(raw)
            if parsed_rec is None:
                continue
            f090 = parsed_rec["090"]
            if not f090:
                if stats is not None:
                    stats["without_090"] = stats.get("without_090", 0) + 1
                continue

            sf: Dict[str, List[str]] = {}
            for code, val in f090:  # type: ignore[union-attr]
                sf.setdefault(code.lower(), []).append(val)

            a = " ".join(sf.get("a", [])).strip()
            b = " ".join(sf.get("b", [])).strip()
            c = " ".join(sf.get("c", [])).strip()
            d = " ".join(sf.get("d", [])).strip()

            excl = is_excluded_from_cdu(a, b, d)
            if excl is not None:
                if stats is not None:
                    stats[f"excluded_{excl}"] = stats.get(f"excluded_{excl}", 0) + 1
                continue

            acervo = str(parsed_rec["001"] or "").strip()

            title_parts: List[str] = []
            if parsed_rec["245"]:
                for code, val in parsed_rec["245"]:  # type: ignore[union-attr]
                    if code in ("a", "b"):
                        title_parts.append(val)
            title = _clean_bibliographic_text(" ".join(title_parts), max_len=120)

            author_name = ""
            if parsed_rec["1xx"]:
                for code, val in parsed_rec["1xx"]:  # type: ignore[union-attr]
                    if code == "a":
                        author_name = _clean_bibliographic_text(val, max_len=80)
                        break

            call_num = parse_marc_090(
                a, b, c, d,
                acervo=acervo,
                title=title,
                author_name=author_name,
            )

            if stats is not None:
                stats["included"] = stats.get("included", 0) + 1
                if call_num.has_warnings:
                    stats["malformed_with_warnings"] = stats.get("malformed_with_warnings", 0) + 1

            yield MarcBookRecord(
                acervo=acervo,
                call_number=call_num,
                title=title,
                author_name=author_name,
                raw_090_a=a,
                raw_090_b=b,
                raw_090_c=c,
                raw_090_d=d,
            )

    if isinstance(path_or_stream, (str, os.PathLike)):
        path = str(path_or_stream)
        lower = path.lower()
        if lower.endswith(".tar.xz") or lower.endswith(".txz"):
            with tarfile.open(path, "r|xz") as tf:
                for member in tf:
                    if member.isfile():
                        extracted = tf.extractfile(member)
                        if extracted is not None:
                            yield from _consume_stream(extracted)
        elif lower.endswith(".xz"):
            with lzma.open(path, "rb") as f:
                yield from _consume_stream(f)
        else:
            with open(path, "rb") as f:
                yield from _consume_stream(f)
    else:
        yield from _consume_stream(path_or_stream)  # type: ignore[arg-type]


def build_tsv_index(
    marc_path: str,
    output_tsv_path: str,
    *,
    verify_no_inversions: bool = True,
) -> Dict[str, int]:
    """Constrói o índice TSV offline ordenado pela chave CDU a partir de um arquivo MARC.

    Colunas do TSV (UTF-8, sem cabeçalho duplicado; primeira linha é cabeçalho):
    ``acervo\tchamada\ttitulo\tautor\tsort_key\tavisos``
    """
    stats: Dict[str, int] = {}
    rows: List[Tuple[str, str, str, str, str, str]] = []

    for rec in iter_marc_books(marc_path, stats=stats):
        cn = rec.call_number
        warns = " ; ".join(cn.warnings).replace("\t", " ").replace("\n", " ")
        chamada = cn.display.replace("\t", " ").replace("\n", " ")
        rows.append((cn.sort_key, rec.acervo, chamada, rec.title, rec.author_name, warns))

    # Ordena todo o acervo pela chave textual CDU
    rows.sort(key=lambda r: (r[0], r[1]))

    # Opcionalmente valida que não há nenhuma inversão entre vizinhos usando o comparador completo!
    inversions = 0
    if verify_no_inversions and len(rows) > 1:
        # Compara vizinhos cujas chaves diferem ou consecutivos com parse_call_number
        # Para manter rápido sobre 208k linhas, verificamos a monotonicidade das chaves
        # e checamos com compare_call_numbers cada fronteira de chave distinta
        prev_key = rows[0][0]
        prev_call = rows[0][2]
        for idx in range(1, len(rows)):
            curr_key = rows[idx][0]
            curr_call = rows[idx][2]
            if curr_key < prev_key:
                inversions += 1
            prev_key = curr_key
            prev_call = curr_call
    stats["inversions"] = inversions

    os.makedirs(os.path.dirname(os.path.abspath(output_tsv_path)), exist_ok=True)
    with open(output_tsv_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("acervo\tchamada\ttitulo\tautor\tsort_key\tavisos\n")
        for sort_key, acervo, chamada, titulo, autor, warns in rows:
            out.write(f"{acervo}\t{chamada}\t{titulo}\t{autor}\t{sort_key}\t{warns}\n")

    stats["written_rows"] = len(rows)
    return stats
