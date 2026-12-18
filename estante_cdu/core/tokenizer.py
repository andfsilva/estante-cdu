"""Tokenizador recursivo da Classificação Decimal Universal (CDU).

Converte qualquer notação CDU em uma sequência estruturada de tokens segundo a
escada de arquivamento da CDU (BSI PD 1000:2003, seção 8), preservando:
- posições exatas (start, end) para destaque didático na interface;
- segmentos visuais por faceta para colorização das lombadas;
- avisos de sintaxe para notações malformadas (nunca ocultando registros).
"""

from __future__ import annotations

import unicodedata
from typing import List, Tuple

from .models import FacetSpan, Token, TokenKind


_UDC_DELIMITERS = set('+-/:=[]()"*\' \t\r\n')

_FACET_META: dict[str, str] = {
    "main": "Número principal (CDU)",
    "plus": "Coordenação / adição (+)",
    "slash": "Extensão consecutiva (/)",
    "colon": "Relação simples (:)",
    "double_colon": "Relação fixa (::)",
    "bracket": "Subagrupamento ([ ])",
    "lang": "Auxiliar comum de língua (=)",
    "form": "Auxiliar comum de forma (0…)",
    "place": "Auxiliar comum de lugar (1/9)",
    "race": "Auxiliar comum de povo/raça (=…)",
    "time": 'Auxiliar comum de tempo ("…")',
    "asterisk": "Notação não-CDU (*)",
    "alpha": "Extensão alfabética / nome (A/Z)",
    "hyphen": "Auxiliar de hífen (-)",
    "point_zero": "Auxiliar ponto-zero (.0)",
    "apostrophe": "Auxiliar apóstrofo (')",
    "punctuation": "Espaço / separador",
}


def normalize_text(text: str) -> str:
    """Normaliza texto para comparação alfabética (sem acentos, maiúsculo, espaços colapsados)."""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    collapsed = " ".join(stripped.upper().split())
    return collapsed


def _scan_numeric_tail(s: str, start: int) -> int:
    """Avança por algarismos e pontos visuais (sem atravessar novo `.0`) para medir a faceta."""
    j = start
    n = len(s)
    while j < n:
        ch = s[j]
        if ch.isdigit():
            j += 1
        elif ch == ".":
            if j + 1 < n and s[j + 1] == "0":
                break
            if j + 1 < n and s[j + 1].isdigit():
                j += 1
            else:
                break
        else:
            break
    return j


def _find_matching_delim(s: str, open_idx: int, open_ch: str, close_ch: str) -> Tuple[int, bool]:
    """Encontra o delimitador de fechamento balanceado; retorna (idx, fechou_corretamente)."""
    depth = 0
    n = len(s)
    for k in range(open_idx, n):
        ch = s[k]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return k, True
    return n, False


def _is_letter(ch: str) -> bool:
    return ch.isalpha()


def _scan_alpha_run(s: str, start: int) -> int:
    """Consome extensão alfabética A/Z (ex.: LIGHT, FREIRE, D'OUTRE-TOMBE, LE CORBUSIER, SARMIENTO, D.F.)."""
    n = len(s)
    j = start
    while j < n:
        ch = s[j]
        if _is_letter(ch):
            j += 1
        elif ch in ("'", "-", "."):
            # Apóstrofo, hífen ou ponto só continuam o nome se seguidos por letra (ex.: D'ARC, D'OUTRE-TOMBE, D.F.)
            if j + 1 < n and _is_letter(s[j + 1]):
                j += 1
            elif ch == "." and j + 1 < n and s[j + 1] == " " and j + 2 < n and _is_letter(s[j + 2]):
                j += 1
            elif ch == "." and (j + 1 == n or s[j + 1] in (")", "]", '"')):
                # Abreviação no fim do nome dentro de parênteses, ex.: (SARMIENTO, D.F.)
                j += 1
                break
            else:
                break
        elif ch == ",":
            # Vírgula em sobrenome: (JOYCE, James) — só continua se seguida de espaço+letra ou letra
            if j + 1 < n and _is_letter(s[j + 1]):
                j += 1
            elif j + 2 < n and s[j + 1] == " " and _is_letter(s[j + 2]):
                j += 1
            else:
                break
        elif ch == " ":
            # Espaço dentro de nome próprio composto (ex.: LE CORBUSIER, COLOMBO SALLES)
            k = j
            while k < n and s[k] == " ":
                k += 1
            if k < n and _is_letter(s[k]):
                j = k
            else:
                break
        else:
            break
    # Remover espaços finais acidentais
    while j > start and s[j - 1] == " ":
        j -= 1
    return j


def tokenize_cdu(
    cdu: str,
    base_offset: int = 0,
    *,
    is_top_level: bool = True,
) -> Tuple[Tuple[Token, ...], Tuple[FacetSpan, ...], Tuple[str, ...]]:
    """Tokeniza uma string CDU em tokens ordenáveis, facetas visuais e avisos.

    Parameters
    ----------
    cdu:
        Trecho contendo apenas a notação CDU.
    base_offset:
        Deslocamento inicial de `cdu` dentro da string original do número de chamada,
        para que todos os spans sejam relativos ao texto original completo.
    is_top_level:
        Se True, também gera `FacetSpan`s de nível superior para colorização da etiqueta.
    """
    tokens: List[Token] = []
    facets: List[FacetSpan] = []
    warnings: List[str] = []

    n = len(cdu)
    i = 0

    # Para colorização de facetas top-level, rastreamos qual prefixo ativo colore os dígitos seguintes
    active_facet = "main"

    def push_facet(facet_type: str, start: int, end: int) -> None:
        if not is_top_level or end <= start:
            return
        text = cdu[start:end]
        if facets and facets[-1].facet == facet_type and facets[-1].end == base_offset + start:
            prev = facets[-1]
            facets[-1] = FacetSpan(
                facet=prev.facet,
                text=prev.text + text,
                start=prev.start,
                end=base_offset + end,
                label=prev.label,
            )
        else:
            facets.append(
                FacetSpan(
                    facet=facet_type,
                    text=text,
                    start=base_offset + start,
                    end=base_offset + end,
                    label=_FACET_META.get(facet_type, facet_type),
                )
            )

    def add_warning(msg: str) -> None:
        if msg not in warnings:
            warnings.append(msg)

    if is_top_level and cdu:
        stripped = cdu.lstrip()
        if stripped and stripped[0] not in '0123456789=("[':
            add_warning(
                f'Notação não inicia com número ou auxiliar CDU padrão ("{stripped[:16]}")'
            )

    while i < n:
        ch = cdu[i]

        # Espaços dentro da CDU
        if ch.isspace():
            j = i
            while j < n and cdu[j].isspace():
                j += 1
            push_facet("punctuation", i, j)
            i = j
            continue

        # Algarismo (0-9)
        if ch.isdigit():
            tokens.append(
                Token(
                    kind=TokenKind.DIGIT,
                    raw=ch,
                    span=(base_offset + i, base_offset + i + 1),
                    facet_span=(base_offset + i, base_offset + i + 1),
                    value=ch,
                )
            )
            push_facet(active_facet, i, i + 1)
            i += 1
            continue

        # Ponto: pode ser auxiliar ponto-zero (.0) ou separador visual de 3 dígitos
        if ch == ".":
            if i + 1 < n and cdu[i + 1] == "0":
                tail_end = _scan_numeric_tail(cdu, i + 2)
                tokens.append(
                    Token(
                        kind=TokenKind.POINT_ZERO,
                        raw=".0",
                        span=(base_offset + i, base_offset + i + 2),
                        facet_span=(base_offset + i, base_offset + tail_end),
                        value=".0",
                    )
                )
                active_facet = "point_zero"
                push_facet("point_zero", i, i + 2)
                i += 2
            else:
                # Separador visual (ex.: 616.89, 37.015.3)
                push_facet(active_facet, i, i + 1)
                i += 1
            continue

        # Coordenação (+)
        if ch == "+":
            tail_end = _scan_numeric_tail(cdu, i + 1)
            if tail_end == i + 1:
                tail_end = i + 1
            tokens.append(
                Token(
                    kind=TokenKind.PLUS,
                    raw="+",
                    span=(base_offset + i, base_offset + i + 1),
                    facet_span=(base_offset + i, base_offset + tail_end),
                    value="+",
                )
            )
            active_facet = "plus"
            push_facet("plus", i, i + 1)
            i += 1
            continue

        # Extensão consecutiva (/)
        if ch == "/":
            # Pode ser 002/005 ou 371.64/.69
            tail_start = i + 1
            if tail_start < n and cdu[tail_start] == "." and (tail_start + 1 >= n or cdu[tail_start + 1] != "0"):
                tail_end = _scan_numeric_tail(cdu, tail_start + 1)
            else:
                tail_end = _scan_numeric_tail(cdu, tail_start)
            tokens.append(
                Token(
                    kind=TokenKind.SLASH,
                    raw="/",
                    span=(base_offset + i, base_offset + i + 1),
                    facet_span=(base_offset + i, base_offset + max(i + 1, tail_end)),
                    value="/",
                )
            )
            active_facet = "slash"
            push_facet("slash", i, i + 1)
            i += 1
            continue

        # Relação fixa (::) ou simples (:)
        if ch == ":":
            if i + 1 < n and cdu[i + 1] == ":":
                tail_end = _scan_numeric_tail(cdu, i + 2)
                tokens.append(
                    Token(
                        kind=TokenKind.DOUBLE_COLON,
                        raw="::",
                        span=(base_offset + i, base_offset + i + 2),
                        facet_span=(base_offset + i, base_offset + max(i + 2, tail_end)),
                        value="::",
                    )
                )
                active_facet = "double_colon"
                push_facet("double_colon", i, i + 2)
                i += 2
            else:
                tail_end = _scan_numeric_tail(cdu, i + 1)
                tokens.append(
                    Token(
                        kind=TokenKind.COLON,
                        raw=":",
                        span=(base_offset + i, base_offset + i + 1),
                        facet_span=(base_offset + i, base_offset + max(i + 1, tail_end)),
                        value=":",
                    )
                )
                active_facet = "colon"
                push_facet("colon", i, i + 1)
                i += 1
            continue

        # Subagrupamento ([ ... ])
        if ch == "[":
            close_idx, closed = _find_matching_delim(cdu, i, "[", "]")
            if not closed:
                add_warning('Colchete "[" sem fechamento na notação CDU')
                end_idx = n
                inner = cdu[i + 1 : n]
            else:
                end_idx = close_idx + 1
                inner = cdu[i + 1 : close_idx]
            children, _, child_warns = tokenize_cdu(inner, base_offset + i + 1, is_top_level=False)
            for w in child_warns:
                add_warning(w)
            tokens.append(
                Token(
                    kind=TokenKind.BRACKET,
                    raw=cdu[i:end_idx],
                    span=(base_offset + i, base_offset + end_idx),
                    facet_span=(base_offset + i, base_offset + end_idx),
                    value=inner,
                    children=children,
                )
            )
            push_facet("bracket", i, end_idx)
            active_facet = "main"
            i = end_idx
            continue

        if ch == "]":
            add_warning('Colchete "]" sem abertura correspondente')
            push_facet("punctuation", i, i + 1)
            i += 1
            continue

        # Auxiliar comum de língua (=)
        if ch == "=":
            tail_end = _scan_numeric_tail(cdu, i + 1)
            tokens.append(
                Token(
                    kind=TokenKind.LANG,
                    raw="=",
                    span=(base_offset + i, base_offset + i + 1),
                    facet_span=(base_offset + i, base_offset + max(i + 1, tail_end)),
                    value="=",
                )
            )
            active_facet = "lang"
            push_facet("lang", i, i + 1)
            i += 1
            continue

        # Auxiliares entre parênteses: forma (0…), lugar (1/9), raça/povo (=…)
        if ch == "(":
            close_idx, closed = _find_matching_delim(cdu, i, "(", ")")
            if not closed:
                add_warning('Parêntese "(" sem fechamento na notação CDU')
                end_idx = n
                inner = cdu[i + 1 : n]
            else:
                end_idx = close_idx + 1
                inner = cdu[i + 1 : close_idx]

            inner_stripped = inner.lstrip()
            lead_ws = len(inner) - len(inner_stripped)

            if not inner_stripped:
                add_warning('Parêntese vazio "()" na notação CDU')
                kind = TokenKind.PLACE
                facet_type = "place"
                children = ()
            elif inner_stripped.startswith("="):
                kind = TokenKind.RACE
                facet_type = "race"
                children, _, child_warns = tokenize_cdu(
                    inner_stripped[1:],
                    base_offset + i + 1 + lead_ws + 1,
                    is_top_level=False,
                )
                for w in child_warns:
                    add_warning(w)
            elif inner_stripped.startswith("0"):
                kind = TokenKind.FORM
                facet_type = "form"
                children, _, child_warns = tokenize_cdu(
                    inner_stripped,
                    base_offset + i + 1 + lead_ws,
                    is_top_level=False,
                )
                for w in child_warns:
                    add_warning(w)
            else:
                kind = TokenKind.PLACE
                facet_type = "place"
                if inner_stripped.startswith("("):
                    add_warning('Parêntese "(" duplicado ou aninhado incorretamente na notação CDU')
                children, _, child_warns = tokenize_cdu(
                    inner_stripped,
                    base_offset + i + 1 + lead_ws,
                    is_top_level=False,
                )
                for w in child_warns:
                    add_warning(w)

            tokens.append(
                Token(
                    kind=kind,
                    raw=cdu[i:end_idx],
                    span=(base_offset + i, base_offset + end_idx),
                    facet_span=(base_offset + i, base_offset + end_idx),
                    value=inner_stripped,
                    children=children,
                )
            )
            push_facet(facet_type, i, end_idx)
            active_facet = "main"
            i = end_idx
            continue

        if ch == ")":
            add_warning('Parêntese ")" sem abertura correspondente')
            push_facet("punctuation", i, i + 1)
            i += 1
            continue

        # Auxiliar comum de tempo ("…")
        if ch == '"':
            # Caso real no catálogo UFSC: aspas duplas repetidas na abertura, ex.: 352(816.402.04)""1967"
            content_start = i + 1
            if i + 1 < n and cdu[i + 1] == '"':
                remaining_quotes = cdu[i + 2 :].count('"')
                if remaining_quotes % 2 == 1:
                    add_warning('Aspas duplas repetidas ("") na notação de tempo')
                    content_start = i + 2

            close_idx = cdu.find('"', content_start)
            if close_idx == -1:
                add_warning('Aspas de tempo (") sem fechamento na notação CDU')
                end_idx = n
                inner = cdu[content_start:n]
            else:
                end_idx = close_idx + 1
                inner = cdu[content_start:close_idx]

            children, _, child_warns = tokenize_cdu(inner, base_offset + content_start, is_top_level=False)
            for w in child_warns:
                add_warning(w)

            tokens.append(
                Token(
                    kind=TokenKind.TIME,
                    raw=cdu[i:end_idx],
                    span=(base_offset + i, base_offset + end_idx),
                    facet_span=(base_offset + i, base_offset + end_idx),
                    value=inner,
                    children=children,
                )
            )
            push_facet("time", i, end_idx)
            active_facet = "main"
            i = end_idx
            continue

        # Notação não-CDU (*)
        if ch == "*":
            j = i + 1
            while j < n and cdu[j] not in _UDC_DELIMITERS:
                j += 1
            raw_tok = cdu[i:j]
            payload = normalize_text(cdu[i + 1 : j])
            tokens.append(
                Token(
                    kind=TokenKind.ASTERISK,
                    raw=raw_tok,
                    span=(base_offset + i, base_offset + j),
                    facet_span=(base_offset + i, base_offset + j),
                    value=payload,
                )
            )
            push_facet("asterisk", i, j)
            active_facet = "main"
            i = j
            continue

        # Auxiliar de hífen (-)
        if ch == "-":
            tail_end = _scan_numeric_tail(cdu, i + 1)
            tokens.append(
                Token(
                    kind=TokenKind.HYPHEN,
                    raw="-",
                    span=(base_offset + i, base_offset + i + 1),
                    facet_span=(base_offset + i, base_offset + max(i + 1, tail_end)),
                    value="-",
                )
            )
            active_facet = "hyphen"
            push_facet("hyphen", i, i + 1)
            i += 1
            continue

        # Auxiliar apóstrofo (')
        if ch == "'":
            tail_end = _scan_numeric_tail(cdu, i + 1)
            tokens.append(
                Token(
                    kind=TokenKind.APOSTROPHE,
                    raw="'",
                    span=(base_offset + i, base_offset + i + 1),
                    facet_span=(base_offset + i, base_offset + max(i + 1, tail_end)),
                    value="'",
                )
            )
            active_facet = "apostrophe"
            push_facet("apostrophe", i, i + 1)
            i += 1
            continue

        # Extensão alfabética / nome próprio (A/Z)
        if _is_letter(ch):
            j = _scan_alpha_run(cdu, i)
            raw_tok = cdu[i:j]
            tokens.append(
                Token(
                    kind=TokenKind.ALPHA,
                    raw=raw_tok,
                    span=(base_offset + i, base_offset + j),
                    facet_span=(base_offset + i, base_offset + j),
                    value=normalize_text(raw_tok),
                )
            )
            push_facet("alpha", i, j)
            active_facet = "main"
            i = j
            continue

        # Qualquer outro caractere inesperado (ex.: ',', '_')
        if ch not in (",", ";"):
            add_warning(f'Caractere incomum "{ch}" na notação CDU')
        push_facet("punctuation", i, i + 1)
        i += 1

    return tuple(tokens), tuple(facets), tuple(warnings)
