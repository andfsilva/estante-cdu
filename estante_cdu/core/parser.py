"""Parser de números de chamada da BU/UFSC e formatos gerais da CDU.

Aceita todos os formatos reais e didáticos:
- Formato completo de etiqueta: ``869.0(81)-31 R175v 84.ed. v.1 ex.2``
- Formato MARC 090 com subcampos: ``869.0(81)-31$bR175v$c84.ed.`` ou ``$a...$b...$c...$d...``
- Marca de coleção no fim ou início: ``025.3 B582b /R``, ``R 025.3 B582b``
- Formato da API Pergamum com espaço dentro da CDU: ``869.0(81) 2 G633h``
- Apenas notação CDU (sem autor/edição): ``37(816.4)``, ``=112.2``, ``622*F``
- Notações malformadas: preservadas com lista de avisos em vez de descartadas.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from .models import AuthorMark, FacetSpan, ParsedCallNumber
from .sort_key import make_sort_key
from .tokenizer import normalize_text, tokenize_cdu


# Coleções conhecidas na BU/UFSC (estantes separadas do Acervo Geral)
KNOWN_COLLECTIONS = frozenset({
    "R", "CE", "IBGE", "R-IBGE", "CG", "F", "AG", "OR", "OB", "FO", "PE",
    "REF", "COLECAO ESPECIAL", "CEOR", "CEAV", "BRAILLE", "CD", "DVD",
})

# Padrões para metadados de cauda (edição, tomo, volume, exemplar)
_RE_EDITION = re.compile(
    r"^(?P<num>\d+)\s*\.?\s*ed\.?(?:[a-zà-ÿ.]*)?$",
    re.IGNORECASE,
)
_RE_TOMO = re.compile(
    r"^(?:t\.?|tomo)\s*(?P<num>\d+)$",
    re.IGNORECASE,
)
_RE_VOLUME = re.compile(
    r"^(?:v\.?|vol\.?|volume)\s*(?P<num>\d+)$",
    re.IGNORECASE,
)
_RE_EXEMPLAR = re.compile(
    r"^(?:ex\.?|exemplar)\s*(?P<num>\d+)$",
    re.IGNORECASE,
)
# Notação de autor (Cutter-Sanborn / PHA): 1 ou 2 letras (ex.: A474, R175v, S849c, A5a, B12, Ch45a)
_RE_AUTHOR = re.compile(
    r"^(?P<letter>[A-Za-zÀ-ÿ]{1,2})(?P<digits>\d+)(?P<work>[A-Za-zÀ-ÿ0-9]*)$"
)
# Token de coleção explícita com barra: /R, /CG, /CE
_RE_SLASH_COLLECTION = re.compile(r"^/(?P<col>[A-Za-z][A-Za-z0-9-]*)$")
# Autor colado com /R sem espaço (ex.: B582b/R)
_RE_AUTHOR_WITH_SLASH_COL = re.compile(
    r"^(?P<author>[A-Za-zÀ-ÿ]{1,2}\d+[A-Za-zÀ-ÿ0-9]*)/(?P<col>[A-Za-z][A-Za-z0-9-]*)$"
)


def parse_author_mark(text: str, start_offset: int) -> Optional[AuthorMark]:
    """Analisa uma notação de autor + marca da obra preservando os spans exatos."""
    m = _RE_AUTHOR.match(text)
    if not m:
        return None
    # Em chamada sem subcampo MARC, Cutter começa com letra maiúscula
    raw_letter = m.group("letter")
    raw_digits = m.group("digits")
    raw_work = m.group("work")
    l_s, l_e = m.span("letter")
    d_s, d_e = m.span("digits")
    w_s, w_e = m.span("work")
    return AuthorMark(
        raw=text,
        letter=normalize_text(raw_letter),
        digits=raw_digits,
        work=normalize_text(raw_work).lower(),
        span=(start_offset, start_offset + len(text)),
        letter_span=(start_offset + l_s, start_offset + l_e),
        digits_span=(start_offset + d_s, start_offset + d_e),
        work_span=(start_offset + w_s, start_offset + w_e),
    )


def _is_probable_author_token(text: str) -> bool:
    """Verifica se um token livre (fora de MARC) parece notação de autor Cutter/PHA."""
    if not text or not text[0].isupper():
        return False
    m = _RE_AUTHOR.match(text)
    if not m:
        return False
    # Evitar confundir abreviações de 2 letras maiúsculas + número como códigos de coleção (ex.: CE01)
    # Em PHA/Cutter-Sanborn, 1 letra maiúscula (A474, A5a, R175v) ou 2 letras (Ch45a, Sc12)
    letter = m.group("letter")
    if len(letter) == 2 and letter[1].isupper():
        return False
    return True


def _parse_marc_subfields_text(raw: str) -> Optional[List[Tuple[str, str, int, int]]]:
    """Detecta e extrai subcampos MARC de texto ($a/$b/$c/$d ou \\x1fa/\\x1fb...)."""
    if "\x1f" in raw:
        delim = "\x1f"
    elif re.search(r"\$[a-dA-D]", raw):
        delim = "$"
    else:
        return None

    result: List[Tuple[str, str, int, int]] = []
    # Pode começar com CDU direta antes do primeiro $b, ex.: "869.0(81)-31$bR175v$c84.ed."
    pattern = re.compile(re.escape(delim) + r"([a-zA-Z0-9])")
    matches = list(pattern.finditer(raw))
    if not matches:
        return None

    if matches[0].start() > 0:
        lead = raw[: matches[0].start()]
        if lead.strip():
            ls = len(lead) - len(lead.lstrip())
            le = len(lead.rstrip())
            result.append(("a", lead.strip(), ls, le))

    for idx, m in enumerate(matches):
        code = m.group(1).lower()
        val_start = m.end()
        val_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
        segment = raw[val_start:val_end]
        stripped = segment.strip()
        if stripped:
            s_off = val_start + (len(segment) - len(segment.lstrip()))
            e_off = val_start + len(segment.rstrip())
            result.append((code, stripped, s_off, e_off))

    return result


def _merge_split_tokens(tokens_with_spans: List[Tuple[str, int, int]]) -> List[Tuple[str, int, int]]:
    """Une pares separados por espaço que formam uma mesma unidade de metadado:
    ex.: '84.' + 'ed.' -> '84. ed.'; 'v.' + '1' -> 'v. 1'; 'ex.' + '2' -> 'ex. 2'; 't.' + '1' -> 't. 1'.
    """
    merged: List[Tuple[str, int, int]] = []
    i = 0
    n = len(tokens_with_spans)
    while i < n:
        tok, s, e = tokens_with_spans[i]
        if i + 1 < n:
            nxt, ns, ne = tokens_with_spans[i + 1]
            # "84." + "ed." ou "84" + "ed." ou "2." + "ed.rev.a."
            if re.match(r"^\d+\.?$", tok) and re.match(r"^ed\.?(?:[a-zà-ÿ.]*)?$", nxt, re.IGNORECASE):
                merged.append((f"{tok} {nxt}", s, ne))
                i += 2
                continue
            # "v." + "1", "V." + "1", "vol." + "2", "t." + "1", "tomo" + "2", "ex." + "2"
            if re.match(r"^(?:v\.?|vol\.?|volume|t\.?|tomo|ex\.?|exemplar)$", tok, re.IGNORECASE) and re.match(r"^\d+$", nxt):
                merged.append((f"{tok} {nxt}", s, ne))
                i += 2
                continue
        merged.append((tok, s, e))
        i += 1
    return merged


def _build_facets_and_result(
    *,
    raw: str,
    collection: str,
    collection_span: Optional[Tuple[int, int]],
    cdu_raw: str,
    cdu_span: Tuple[int, int],
    author: Optional[AuthorMark],
    edition: int,
    edition_raw: str,
    edition_span: Optional[Tuple[int, int]],
    tomo: int,
    tomo_raw: str,
    tomo_span: Optional[Tuple[int, int]],
    volume: int,
    volume_raw: str,
    volume_span: Optional[Tuple[int, int]],
    exemplar: int,
    exemplar_raw: str,
    exemplar_span: Optional[Tuple[int, int]],
    extra_warnings: List[str],
    acervo: str = "",
    title: str = "",
    author_name: str = "",
) -> ParsedCallNumber:
    tokens, cdu_facets, cdu_warnings = tokenize_cdu(cdu_raw, base_offset=cdu_span[0], is_top_level=True)

    # Avisos combinados sem duplicação
    warnings: List[str] = list(cdu_warnings)
    for w in extra_warnings:
        if w not in warnings:
            warnings.append(w)

    # Monta facetas completas ordenadas por posição no texto original
    all_facets: List[FacetSpan] = list(cdu_facets)
    if author is not None:
        all_facets.append(
            FacetSpan(
                facet="author",
                text=author.raw,
                start=author.span[0],
                end=author.span[1],
                label="Notação de autor + marca da obra (Cutter/PHA)",
            )
        )
    if edition_span is not None and edition_raw:
        all_facets.append(
            FacetSpan(
                facet="edition",
                text=edition_raw,
                start=edition_span[0],
                end=edition_span[1],
                label=f"Edição ({edition}ª ed.)",
            )
        )
    if tomo_span is not None and tomo_raw:
        all_facets.append(
            FacetSpan(
                facet="volume",
                text=tomo_raw,
                start=tomo_span[0],
                end=tomo_span[1],
                label=f"Tomo ({tomo})",
            )
        )
    if volume_span is not None and volume_raw:
        all_facets.append(
            FacetSpan(
                facet="volume",
                text=volume_raw,
                start=volume_span[0],
                end=volume_span[1],
                label=f"Volume ({volume})",
            )
        )
    if exemplar_span is not None and exemplar_raw:
        all_facets.append(
            FacetSpan(
                facet="volume",
                text=exemplar_raw,
                start=exemplar_span[0],
                end=exemplar_span[1],
                label=f"Exemplar ({exemplar})",
            )
        )
    if collection_span is not None and collection:
        all_facets.append(
            FacetSpan(
                facet="collection",
                text=raw[collection_span[0] : collection_span[1]],
                start=collection_span[0],
                end=collection_span[1],
                label=f"Marca de coleção ({collection})",
            )
        )
    all_facets.sort(key=lambda f: f.start)

    # Forma limpa de exibição para a lombada
    display_parts: List[str] = []
    if cdu_raw:
        display_parts.append(cdu_raw)
    if author is not None:
        display_parts.append(author.raw)
    if edition_raw:
        display_parts.append(edition_raw)
    if tomo_raw:
        display_parts.append(tomo_raw)
    if volume_raw:
        display_parts.append(volume_raw)
    if exemplar_raw:
        display_parts.append(exemplar_raw)
    if collection:
        display_parts.append(f"/{collection}")
    display = " ".join(display_parts) if display_parts else raw.strip()

    parsed_prelim = ParsedCallNumber(
        raw=raw,
        display=display,
        collection=collection,
        collection_span=collection_span,
        cdu_raw=cdu_raw,
        cdu_span=cdu_span,
        tokens=tokens,
        author=author,
        edition=edition,
        edition_raw=edition_raw,
        edition_span=edition_span,
        tomo=tomo,
        tomo_raw=tomo_raw,
        tomo_span=tomo_span,
        volume=volume,
        volume_raw=volume_raw,
        volume_span=volume_span,
        exemplar=exemplar,
        exemplar_raw=exemplar_raw,
        exemplar_span=exemplar_span,
        facets=tuple(all_facets),
        warnings=tuple(warnings),
        sort_key="",
        acervo=acervo,
        title=title,
        author_name=author_name,
    )
    sort_key = make_sort_key(parsed_prelim)
    return ParsedCallNumber(
        raw=parsed_prelim.raw,
        display=parsed_prelim.display,
        collection=parsed_prelim.collection,
        collection_span=parsed_prelim.collection_span,
        cdu_raw=parsed_prelim.cdu_raw,
        cdu_span=parsed_prelim.cdu_span,
        tokens=parsed_prelim.tokens,
        author=parsed_prelim.author,
        edition=parsed_prelim.edition,
        edition_raw=parsed_prelim.edition_raw,
        edition_span=parsed_prelim.edition_span,
        tomo=parsed_prelim.tomo,
        tomo_raw=parsed_prelim.tomo_raw,
        tomo_span=parsed_prelim.tomo_span,
        volume=parsed_prelim.volume,
        volume_raw=parsed_prelim.volume_raw,
        volume_span=parsed_prelim.volume_span,
        exemplar=parsed_prelim.exemplar,
        exemplar_raw=parsed_prelim.exemplar_raw,
        exemplar_span=parsed_prelim.exemplar_span,
        facets=parsed_prelim.facets,
        warnings=parsed_prelim.warnings,
        sort_key=sort_key,
        acervo=acervo,
        title=title,
        author_name=author_name,
    )


def _extract_tail_metadata(
    parts: List[Tuple[str, int, int]],
    *,
    allow_collection_words: bool = True,
) -> Tuple[
    List[Tuple[str, int, int]],
    str,
    Optional[Tuple[int, int]],
    int,
    str,
    Optional[Tuple[int, int]],
    int,
    str,
    Optional[Tuple[int, int]],
    int,
    str,
    Optional[Tuple[int, int]],
    int,
    str,
    Optional[Tuple[int, int]],
]:
    """Consome da direita para a esquerda metadados de coleção/edição/tomo/volume/exemplar."""
    collection = ""
    collection_span: Optional[Tuple[int, int]] = None
    edition = 1
    edition_raw = ""
    edition_span: Optional[Tuple[int, int]] = None
    tomo = 0
    tomo_raw = ""
    tomo_span: Optional[Tuple[int, int]] = None
    volume = 0
    volume_raw = ""
    volume_span: Optional[Tuple[int, int]] = None
    exemplar = 0
    exemplar_raw = ""
    exemplar_span: Optional[Tuple[int, int]] = None

    remaining = list(parts)
    while remaining:
        tok, s, e = remaining[-1]
        # Coleção com barra (/R, /CG...)
        m_sc = _RE_SLASH_COLLECTION.match(tok)
        if m_sc and not collection and len(remaining) > 1:
            collection = m_sc.group("col").upper()
            collection_span = (s, e)
            remaining.pop()
            continue

        m_ex = _RE_EXEMPLAR.match(tok)
        if m_ex and exemplar == 0 and len(remaining) > 1:
            exemplar = int(m_ex.group("num"))
            exemplar_raw = tok
            exemplar_span = (s, e)
            remaining.pop()
            continue

        m_vol = _RE_VOLUME.match(tok)
        if m_vol and volume == 0 and len(remaining) > 1:
            volume = int(m_vol.group("num"))
            volume_raw = tok
            volume_span = (s, e)
            remaining.pop()
            continue

        m_tom = _RE_TOMO.match(tok)
        if m_tom and tomo == 0 and len(remaining) > 1:
            tomo = int(m_tom.group("num"))
            tomo_raw = tok
            tomo_span = (s, e)
            remaining.pop()
            continue

        m_ed = _RE_EDITION.match(tok)
        if m_ed and not edition_raw and len(remaining) > 1:
            edition = max(1, int(m_ed.group("num")))
            edition_raw = tok
            edition_span = (s, e)
            remaining.pop()
            continue

        if (
            allow_collection_words
            and not collection
            and len(remaining) > 1
            and tok.upper() in KNOWN_COLLECTIONS
        ):
            collection = tok.upper()
            collection_span = (s, e)
            remaining.pop()
            continue

        break

    return (
        remaining,
        collection,
        collection_span,
        edition,
        edition_raw,
        edition_span,
        tomo,
        tomo_raw,
        tomo_span,
        volume,
        volume_raw,
        volume_span,
        exemplar,
        exemplar_raw,
        exemplar_span,
    )


def parse_call_number(
    raw: str,
    *,
    acervo: str = "",
    title: str = "",
    author_name: str = "",
) -> ParsedCallNumber:
    """Analisa qualquer número de chamada (só CDU, etiqueta completa, MARC ou API)."""
    original = raw.strip()
    if not original:
        return _build_facets_and_result(
            raw=original,
            collection="",
            collection_span=None,
            cdu_raw="",
            cdu_span=(0, 0),
            author=None,
            edition=1,
            edition_raw="",
            edition_span=None,
            tomo=0,
            tomo_raw="",
            tomo_span=None,
            volume=0,
            volume_raw="",
            volume_span=None,
            exemplar=0,
            exemplar_raw="",
            exemplar_span=None,
            extra_warnings=["Número de chamada vazio"],
            acervo=acervo,
            title=title,
            author_name=author_name,
        )

    extra_warnings: List[str] = []

    # 1. Formato MARC com subcampos ($a, $b, $c, $d ou \x1f)
    marc_sfs = _parse_marc_subfields_text(original)
    if marc_sfs is not None:
        cdu_raw = ""
        cdu_span = (0, 0)
        author: Optional[AuthorMark] = None
        collection = ""
        collection_span: Optional[Tuple[int, int]] = None
        edition = 1
        edition_raw = ""
        edition_span: Optional[Tuple[int, int]] = None
        tomo = 0
        tomo_raw = ""
        tomo_span: Optional[Tuple[int, int]] = None
        volume = 0
        volume_raw = ""
        volume_span: Optional[Tuple[int, int]] = None
        exemplar = 0
        exemplar_raw = ""
        exemplar_span: Optional[Tuple[int, int]] = None

        for code, val, s, e in marc_sfs:
            if code == "a":
                if not cdu_raw:
                    cdu_raw = val
                    cdu_span = (s, e)
                else:
                    cdu_raw = f"{cdu_raw} {val}"
                    cdu_span = (cdu_span[0], e)
            elif code == "b":
                # $b pode conter autor + marca de coleção no fim: ex. "B582b /R" ou "B582b/R"
                b_tokens = [(m.group(0), s + m.start(), s + m.end()) for m in re.finditer(r"\S+", val)]
                b_tokens = _merge_split_tokens(b_tokens)
                # Checar /R colado no token de autor
                if len(b_tokens) == 1:
                    m_col = _RE_AUTHOR_WITH_SLASH_COL.match(b_tokens[0][0])
                    if m_col:
                        au_txt = m_col.group("author")
                        col_txt = m_col.group("col")
                        author = parse_author_mark(au_txt, b_tokens[0][1])
                        collection = col_txt.upper()
                        collection_span = (b_tokens[0][1] + len(au_txt), b_tokens[0][2])
                        continue
                # Extrair eventual /R ou coleção no fim de $b
                if len(b_tokens) >= 2:
                    m_sc = _RE_SLASH_COLLECTION.match(b_tokens[-1][0])
                    if m_sc:
                        collection = m_sc.group("col").upper()
                        collection_span = (b_tokens[-1][1], b_tokens[-1][2])
                        b_tokens.pop()
                if b_tokens and author is None:
                    cand_txt, cand_s, cand_e = b_tokens[0]
                    author = parse_author_mark(cand_txt, cand_s)
                    if author is None and cand_txt.upper() in KNOWN_COLLECTIONS and not collection:
                        collection = cand_txt.upper()
                        collection_span = (cand_s, cand_e)
            elif code in ("c", "d"):
                # $c/$d podem conter edição, volume, tomo, exemplar ou coleção local (R, CE, IBGE)
                cd_tokens = [(m.group(0), s + m.start(), s + m.end()) for m in re.finditer(r"\S+", val)]
                cd_tokens = _merge_split_tokens(cd_tokens)
                for tok, ts, te in cd_tokens:
                    m_ed = _RE_EDITION.match(tok)
                    if m_ed and not edition_raw:
                        edition = max(1, int(m_ed.group("num")))
                        edition_raw = tok
                        edition_span = (ts, te)
                        continue
                    m_vol = _RE_VOLUME.match(tok)
                    if m_vol and volume == 0:
                        volume = int(m_vol.group("num"))
                        volume_raw = tok
                        volume_span = (ts, te)
                        continue
                    m_tom = _RE_TOMO.match(tok)
                    if m_tom and tomo == 0:
                        tomo = int(m_tom.group("num"))
                        tomo_raw = tok
                        tomo_span = (ts, te)
                        continue
                    m_ex = _RE_EXEMPLAR.match(tok)
                    if m_ex and exemplar == 0:
                        exemplar = int(m_ex.group("num"))
                        exemplar_raw = tok
                        exemplar_span = (ts, te)
                        continue
                    m_sc = _RE_SLASH_COLLECTION.match(tok)
                    if m_sc and not collection:
                        collection = m_sc.group("col").upper()
                        collection_span = (ts, te)
                        continue
                    if tok.upper() in KNOWN_COLLECTIONS and not collection:
                        collection = tok.upper()
                        collection_span = (ts, te)
                        continue

        return _build_facets_and_result(
            raw=original,
            collection=collection,
            collection_span=collection_span,
            cdu_raw=cdu_raw,
            cdu_span=cdu_span,
            author=author,
            edition=edition,
            edition_raw=edition_raw,
            edition_span=edition_span,
            tomo=tomo,
            tomo_raw=tomo_raw,
            tomo_span=tomo_span,
            volume=volume,
            volume_raw=volume_raw,
            volume_span=volume_span,
            exemplar=exemplar,
            exemplar_raw=exemplar_raw,
            exemplar_span=exemplar_span,
            extra_warnings=extra_warnings,
            acervo=acervo,
            title=title,
            author_name=author_name,
        )

    # 2. Formato de etiqueta livre / API Pergamum / só CDU
    raw_tokens = [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", original)]
    merged_tokens = _merge_split_tokens(raw_tokens)

    leading_collection = ""
    leading_collection_span: Optional[Tuple[int, int]] = None

    # Marca de coleção no início (ex.: "R 025.3 B582b" ou "CE 869.0(81)-31 A848m")
    if (
        len(merged_tokens) >= 2
        and merged_tokens[0][0].upper() in KNOWN_COLLECTIONS
        and merged_tokens[1][0][0] in '0123456789=("['
    ):
        leading_collection = merged_tokens[0][0].upper()
        leading_collection_span = (merged_tokens[0][1], merged_tokens[0][2])
        merged_tokens = merged_tokens[1:]

    (
        remaining,
        tail_collection,
        tail_collection_span,
        edition,
        edition_raw,
        edition_span,
        tomo,
        tomo_raw,
        tomo_span,
        volume,
        volume_raw,
        volume_span,
        exemplar,
        exemplar_raw,
        exemplar_span,
    ) = _extract_tail_metadata(merged_tokens)

    collection = leading_collection or tail_collection
    collection_span = leading_collection_span or tail_collection_span

    # Verificar se o último token restante é notação de autor (eventualmente com /R colado)
    author: Optional[AuthorMark] = None
    if len(remaining) >= 2:
        last_tok, last_s, last_e = remaining[-1]
        m_ac = _RE_AUTHOR_WITH_SLASH_COL.match(last_tok)
        if m_ac and _is_probable_author_token(m_ac.group("author")):
            au_txt = m_ac.group("author")
            author = parse_author_mark(au_txt, last_s)
            if not collection:
                collection = m_ac.group("col").upper()
                collection_span = (last_s + len(au_txt), last_e)
            remaining.pop()
        elif _is_probable_author_token(last_tok):
            author = parse_author_mark(last_tok, last_s)
            remaining.pop()

    if remaining:
        cdu_start = remaining[0][1]
        cdu_end = remaining[-1][2]
        cdu_raw = original[cdu_start:cdu_end]
        cdu_span = (cdu_start, cdu_end)
    else:
        cdu_raw = original
        cdu_span = (0, len(original))

    return _build_facets_and_result(
        raw=original,
        collection=collection,
        collection_span=collection_span,
        cdu_raw=cdu_raw,
        cdu_span=cdu_span,
        author=author,
        edition=edition,
        edition_raw=edition_raw,
        edition_span=edition_span,
        tomo=tomo,
        tomo_raw=tomo_raw,
        tomo_span=tomo_span,
        volume=volume,
        volume_raw=volume_raw,
        volume_span=volume_span,
        exemplar=exemplar,
        exemplar_raw=exemplar_raw,
        exemplar_span=exemplar_span,
        extra_warnings=extra_warnings,
        acervo=acervo,
        title=title,
        author_name=author_name,
    )


def parse_marc_090(
    a: str,
    b: str = "",
    c: str = "",
    d: str = "",
    *,
    acervo: str = "",
    title: str = "",
    author_name: str = "",
) -> ParsedCallNumber:
    """Constrói e analisa um número de chamada a partir dos subcampos MARC 090 ($a, $b, $c, $d)."""
    a = a.strip()
    b = b.strip()
    c = c.strip()
    d = d.strip()

    # Reconstrói a forma de etiqueta legível preservando a estrutura exata dos subcampos
    parts: List[str] = []
    spans: dict[str, Tuple[int, int]] = {}
    cursor = 0

    def append_part(key: str, text: str) -> None:
        nonlocal cursor
        if not text:
            return
        if parts:
            cursor += 1  # espaço
        start = cursor
        parts.append(text)
        cursor += len(text)
        spans[key] = (start, cursor)

    append_part("a", a)
    append_part("b", b)
    append_part("c", c)
    append_part("d", d)

    full_text = " ".join(parts)

    # Usa parse_call_number em forma MARC interna apenas para extração sem ambiguidade,
    # mas mantém os spans sobre `full_text`!
    cdu_raw = a
    cdu_span = spans.get("a", (0, 0))
    author: Optional[AuthorMark] = None
    collection = ""
    collection_span: Optional[Tuple[int, int]] = None
    edition = 1
    edition_raw = ""
    edition_span: Optional[Tuple[int, int]] = None
    tomo = 0
    tomo_raw = ""
    tomo_span: Optional[Tuple[int, int]] = None
    volume = 0
    volume_raw = ""
    volume_span: Optional[Tuple[int, int]] = None
    exemplar = 0
    exemplar_raw = ""
    exemplar_span: Optional[Tuple[int, int]] = None

    if b and "b" in spans:
        bs, _ = spans["b"]
        b_tokens = [(m.group(0), bs + m.start(), bs + m.end()) for m in re.finditer(r"\S+", b)]
        b_tokens = _merge_split_tokens(b_tokens)
        if len(b_tokens) == 1:
            m_ac = _RE_AUTHOR_WITH_SLASH_COL.match(b_tokens[0][0])
            if m_ac:
                au_txt = m_ac.group("author")
                author = parse_author_mark(au_txt, b_tokens[0][1])
                collection = m_ac.group("col").upper()
                collection_span = (b_tokens[0][1] + len(au_txt), b_tokens[0][2])
                b_tokens = []
        if len(b_tokens) >= 2:
            m_sc = _RE_SLASH_COLLECTION.match(b_tokens[-1][0])
            if m_sc:
                collection = m_sc.group("col").upper()
                collection_span = (b_tokens[-1][1], b_tokens[-1][2])
                b_tokens.pop()
        if b_tokens:
            cand_txt, cand_s, cand_e = b_tokens[0]
            author = parse_author_mark(cand_txt, cand_s)
            if author is None and cand_txt.upper() in KNOWN_COLLECTIONS and not collection:
                collection = cand_txt.upper()
                collection_span = (cand_s, cand_e)

    for key in ("c", "d"):
        val = c if key == "c" else d
        if not val or key not in spans:
            continue
        ks, _ = spans[key]
        k_tokens = [(m.group(0), ks + m.start(), ks + m.end()) for m in re.finditer(r"\S+", val)]
        k_tokens = _merge_split_tokens(k_tokens)
        for tok, ts, te in k_tokens:
            m_ed = _RE_EDITION.match(tok)
            if m_ed and not edition_raw:
                edition = max(1, int(m_ed.group("num")))
                edition_raw = tok
                edition_span = (ts, te)
                continue
            m_vol = _RE_VOLUME.match(tok)
            if m_vol and volume == 0:
                volume = int(m_vol.group("num"))
                volume_raw = tok
                volume_span = (ts, te)
                continue
            m_tom = _RE_TOMO.match(tok)
            if m_tom and tomo == 0:
                tomo = int(m_tom.group("num"))
                tomo_raw = tok
                tomo_span = (ts, te)
                continue
            m_ex = _RE_EXEMPLAR.match(tok)
            if m_ex and exemplar == 0:
                exemplar = int(m_ex.group("num"))
                exemplar_raw = tok
                exemplar_span = (ts, te)
                continue
            m_sc = _RE_SLASH_COLLECTION.match(tok)
            if m_sc and not collection:
                collection = m_sc.group("col").upper()
                collection_span = (ts, te)
                continue
            if tok.upper() in KNOWN_COLLECTIONS and not collection:
                collection = tok.upper()
                collection_span = (ts, te)
                continue

    return _build_facets_and_result(
        raw=full_text,
        collection=collection,
        collection_span=collection_span,
        cdu_raw=cdu_raw,
        cdu_span=cdu_span,
        author=author,
        edition=edition,
        edition_raw=edition_raw,
        edition_span=edition_span,
        tomo=tomo,
        tomo_raw=tomo_raw,
        tomo_span=tomo_span,
        volume=volume,
        volume_raw=volume_raw,
        volume_span=volume_span,
        exemplar=exemplar,
        exemplar_raw=exemplar_raw,
        exemplar_span=exemplar_span,
        extra_warnings=[],
        acervo=acervo,
        title=title,
        author_name=author_name,
    )
