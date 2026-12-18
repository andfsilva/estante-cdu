"""Gerador de chave textual de ordenação matematicamente equivalente ao comparador.

Permite ordenar acervos grandes (~208 mil registros da BU/UFSC) em O(N log N)
com ordenação lexicográfica nativa (Python / SQL / busca binária em TSV),
garantindo ordem 100% idêntica à função `compare_call_numbers`.
"""

from __future__ import annotations

from typing import Sequence

from .models import ParsedCallNumber, Token, TokenKind


# Codificação em ASCII imprimível (sem \t, \n ou caracteres de controle)
# estritamente monotônica conforme a escada de arquivamento da CDU:
# '+' < '/' < FIM < ':' < '::' < '[]' < '=' < '(0)' < '(1/9)' < '(=)' < '""' < '*' < 'A/Z' < '-' < '.0' < "'" < '0'..'9'
_KIND_CODE: dict[TokenKind, str] = {
    TokenKind.PLUS: "A",
    TokenKind.SLASH: "B",
    TokenKind.END: "C",
    TokenKind.COLON: "D",
    TokenKind.DOUBLE_COLON: "E",
    TokenKind.BRACKET: "F",
    TokenKind.LANG: "G",
    TokenKind.FORM: "H",
    TokenKind.PLACE: "I",
    TokenKind.RACE: "J",
    TokenKind.TIME: "K",
    TokenKind.ASTERISK: "L",
    TokenKind.ALPHA: "M",
    TokenKind.HYPHEN: "N",
    TokenKind.POINT_ZERO: "O",
    TokenKind.APOSTROPHE: "P",
}

_DIGIT_CODE: dict[str, str] = {
    "0": "Q",
    "1": "R",
    "2": "S",
    "3": "T",
    "4": "U",
    "5": "V",
    "6": "W",
    "7": "X",
    "8": "Y",
    "9": "Z",
}

# Terminador de campo / payload textual: '!' (ASCII 33).
# Todo caractere de payload textual é mapeado para ASCII >= 34 ('"'),
# garantindo ordem de prefixo exata: "MARX!" < "MARX\"K!" < "MARXA!"
_TERM = "!"


def _encode_payload(text: str) -> str:
    """Codifica texto normalizado usando apenas caracteres estritamente maiores que '!' (33)."""
    out = []
    for ch in text:
        code = ord(ch)
        if ch == " ":
            out.append('"')  # ASCII 34 (> '!' = 33, < '#'..'@'..'A'..'Z')
        elif code <= 33 or ch == "|":
            # Mapeia qualquer caractere <= 33 ou separador de seção '|' para zona segura
            out.append('"')
        else:
            out.append(ch)
    return "".join(out) + _TERM


def encode_tokens(tokens: Sequence[Token]) -> str:
    """Codifica recursivamente uma sequência de tokens CDU em chave prefix-free."""
    parts: list[str] = []
    for tok in tokens:
        if tok.kind == TokenKind.DIGIT:
            parts.append(_DIGIT_CODE.get(tok.value, "Q"))
        elif tok.kind in (
            TokenKind.BRACKET,
            TokenKind.FORM,
            TokenKind.PLACE,
            TokenKind.RACE,
            TokenKind.TIME,
        ):
            parts.append(_KIND_CODE[tok.kind])
            parts.append(encode_tokens(tok.children))
        elif tok.kind in (TokenKind.ASTERISK, TokenKind.ALPHA):
            parts.append(_KIND_CODE[tok.kind])
            parts.append(_encode_payload(tok.value))
        else:
            parts.append(_KIND_CODE[tok.kind])
    # Sentinela FIM ('C'): fica DEPOIS de '+' ('A') e '/' ('B'), e ANTES de ':' ('D')..'9' ('Z')
    parts.append(_KIND_CODE[TokenKind.END])
    return "".join(parts)


def make_sort_key(parsed: ParsedCallNumber) -> str:
    """Gera a chave textual de ordenação completa para um número de chamada.

    Estrutura delimitada por '|' (todos os subcampos são prefix-free ou tamanho fixo):
    1. Coleção: '0' (Acervo Geral) ou '1' + coleção normalizada + '!'
    2. CDU: `encode_tokens(parsed.tokens)` (prefix-free via sentinela 'C')
    3. Autor: '0' (ausente) ou '1' + letra + '!' + dígitos_decimais + '!' + marca_obra + '!'
    4. Edição, tomo, volume, exemplar: inteiros fixos de 6 dígitos (000001..999999)
    """
    # 1. Coleção (Acervo Geral sempre primeiro)
    if not parsed.collection:
        col_part = "0"
    else:
        col_part = "1" + _encode_payload(parsed.collection.upper())

    # 2. CDU (prefix-free)
    cdu_part = encode_tokens(parsed.tokens)

    # 3. Notação de autor + marca da obra
    if parsed.author is None:
        author_part = "0"
    else:
        a = parsed.author
        # Em dígitos decimais: "474" < "48" < "5" -> codificação com terminador '!' (33 < '0'=48)
        # garante "47!" < "474!" < "48!" < "5!"
        author_part = (
            "1"
            + _encode_payload(a.letter)
            + _encode_payload(a.digits)
            + _encode_payload(a.work)
        )

    # 4. Edição, tomo, volume, exemplar (numéricos)
    ed_part = f"{max(0, parsed.edition):06d}"
    tomo_part = f"{max(0, parsed.tomo):06d}"
    vol_part = f"{max(0, parsed.volume):06d}"
    ex_part = f"{max(0, parsed.exemplar):06d}"

    return f"{col_part}|{cdu_part}|{author_part}|{ed_part}|{tomo_part}|{vol_part}|{ex_part}"
