"""Modelos de dados do núcleo puro de ordenação CDU."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional


class TokenKind(IntEnum):
    """Escada canônica de arquivamento da CDU (do geral para o específico).

    Ordem baseada na BSI PD 1000:2003 (seção 8) e na especificação do projeto:
    + < / < FIM < : < :: < [ ] < = < (0…) < (1/9) < (=…) < "…" < * < A/Z < - < .0 < ' < algarismo
    """

    PLUS = 1          # +  coordenação (adição)
    SLASH = 2         # /  extensão consecutiva
    END = 3           # FIM (número simples — sentinela lógica)
    COLON = 4         # :  relação simples
    DOUBLE_COLON = 5  # :: relação fixa / dupla
    BRACKET = 6       # [ ] subagrupamento
    LANG = 7          # =  auxiliar comum de língua
    FORM = 8          # (0…) auxiliar comum de forma
    PLACE = 9         # (1/9) auxiliar comum de lugar
    RACE = 10         # (=…) auxiliar comum de povo / raça / nacionalidade
    TIME = 11         # "…" auxiliar comum de tempo
    ASTERISK = 12     # *  notação não-CDU (asterisco)
    ALPHA = 13        # A/Z extensão alfabética / nome próprio
    HYPHEN = 14       # -  auxiliar de hífen (-0 e -1/-9)
    POINT_ZERO = 15   # .0 auxiliar analítico ponto-zero
    APOSTROPHE = 16   # '  auxiliar analítico apóstrofo
    DIGIT = 17        # 0-9 algarismo seguinte (subdivisão decimal)


TOKEN_KIND_LABELS: dict[TokenKind, str] = {
    TokenKind.PLUS: "coordenação (+)",
    TokenKind.SLASH: "extensão consecutiva (/)",
    TokenKind.END: "fim do número simples",
    TokenKind.COLON: "relação simples (:)",
    TokenKind.DOUBLE_COLON: "relação fixa (::)",
    TokenKind.BRACKET: "subagrupamento ([ ])",
    TokenKind.LANG: "língua (=)",
    TokenKind.FORM: "forma (0…)",
    TokenKind.PLACE: "lugar (1/9)",
    TokenKind.RACE: "povo/nacionalidade (=…)",
    TokenKind.TIME: 'tempo ("…")',
    TokenKind.ASTERISK: "notação não-CDU (*)",
    TokenKind.ALPHA: "extensão alfabética (A/Z)",
    TokenKind.HYPHEN: "hífen (-)",
    TokenKind.POINT_ZERO: "ponto-zero (.0)",
    TokenKind.APOSTROPHE: "apóstrofo (')",
    TokenKind.DIGIT: "subdivisão decimal (algarismo)",
}

TOKEN_KIND_SHORT: dict[TokenKind, str] = {
    TokenKind.PLUS: "+",
    TokenKind.SLASH: "/",
    TokenKind.END: "número simples",
    TokenKind.COLON: ":",
    TokenKind.DOUBLE_COLON: "::",
    TokenKind.BRACKET: "[ ]",
    TokenKind.LANG: "língua (=)",
    TokenKind.FORM: "forma (0…)",
    TokenKind.PLACE: "lugar (1/9)",
    TokenKind.RACE: "povo (=…)",
    TokenKind.TIME: 'tempo ("…")',
    TokenKind.ASTERISK: "asterisco (*)",
    TokenKind.ALPHA: "nome (A/Z)",
    TokenKind.HYPHEN: "hífen (-)",
    TokenKind.POINT_ZERO: "ponto-zero (.0)",
    TokenKind.APOSTROPHE: "apóstrofo (')",
    TokenKind.DIGIT: "subdivisão decimal",
}


@dataclass(frozen=True)
class Token:
    """Um token da notação CDU, preservando posições exatas no texto original."""

    kind: TokenKind
    raw: str
    span: tuple[int, int]                 # Posição exata (start, end) no texto da chamada
    facet_span: tuple[int, int]           # Posição da faceta completa para destaque didático
    value: str = ""                       # Para DIGIT ('0'..'9'), ALPHA/ASTERISK (texto normalizado)
    children: tuple["Token", ...] = ()    # Para facetas delimitadas: BRACKET, FORM, PLACE, RACE, TIME

    def to_dict(self) -> dict:
        return {
            "kind": self.kind.name,
            "rank": int(self.kind),
            "label": TOKEN_KIND_LABELS[self.kind],
            "raw": self.raw,
            "value": self.value,
            "span": list(self.span),
            "facet_span": list(self.facet_span),
            "children": [c.to_dict() for c in self.children],
        }


@dataclass(frozen=True)
class FacetSpan:
    """Segmento visual de uma etiqueta para colorização por faceta na interface."""

    facet: str              # main, plus, slash, colon, double_colon, bracket, lang, form, place, race, time, asterisk, alpha, hyphen, point_zero, apostrophe, author, edition, volume, collection, punctuation
    text: str
    start: int
    end: int
    label: str

    def to_dict(self) -> dict:
        return {
            "facet": self.facet,
            "text": self.text,
            "start": self.start,
            "end": self.end,
            "label": self.label,
        }


@dataclass(frozen=True)
class AuthorMark:
    """Notação de autor (Cutter-Sanborn / PHA) + marca da obra."""

    raw: str
    letter: str                       # Prefixo alfabético normalizado (maiúsculo, sem acento)
    digits: str                       # Algarismos lidos como fração decimal ("474" < "48")
    work: str                         # Marca da obra (vazia vem primeiro, depois alfabética)
    span: tuple[int, int]
    letter_span: tuple[int, int]
    digits_span: tuple[int, int]
    work_span: tuple[int, int]

    def to_dict(self) -> dict:
        return {
            "raw": self.raw,
            "letter": self.letter,
            "digits": self.digits,
            "work": self.work,
            "span": list(self.span),
        }


@dataclass(frozen=True)
class ParsedCallNumber:
    """Número de chamada completamente analisado, com tokens, facetas e avisos."""

    raw: str                          # Texto exato de entrada (ou reconstruído da etiqueta)
    display: str                      # Forma limpa para exibição na lombada
    collection: str = ""              # "" = Acervo Geral; "R", "CE", "IBGE", etc.
    collection_span: Optional[tuple[int, int]] = None
    cdu_raw: str = ""
    cdu_span: tuple[int, int] = (0, 0)
    tokens: tuple[Token, ...] = ()
    author: Optional[AuthorMark] = None
    edition: int = 1                  # Convenção explícita: sem indicação = 1ª edição
    edition_raw: str = ""
    edition_span: Optional[tuple[int, int]] = None
    tomo: int = 0
    tomo_raw: str = ""
    tomo_span: Optional[tuple[int, int]] = None
    volume: int = 0
    volume_raw: str = ""
    volume_span: Optional[tuple[int, int]] = None
    exemplar: int = 0
    exemplar_raw: str = ""
    exemplar_span: Optional[tuple[int, int]] = None
    facets: tuple[FacetSpan, ...] = ()
    warnings: tuple[str, ...] = ()
    sort_key: str = ""
    # Metadados opcionais de catálogo (quando vindo do índice ou API)
    acervo: str = ""
    title: str = ""
    author_name: str = ""

    @property
    def has_warnings(self) -> bool:
        return bool(self.warnings)

    @property
    def section_label(self) -> str:
        if not self.collection:
            return "Acervo Geral"
        names = {
            "R": "Referência (/R)",
            "CE": "Coleção Especial (CE)",
            "IBGE": "Coleção IBGE",
            "R-IBGE": "Referência IBGE (R-IBGE)",
            "CG": "Coleção Geral (CG)",
            "F": "Folhetos (F)",
            "AG": "Acervo Geral (AG)",
        }
        return names.get(self.collection, f"Coleção {self.collection}")

    def to_dict(self) -> dict:
        return {
            "raw": self.raw,
            "display": self.display,
            "collection": self.collection,
            "section_label": self.section_label,
            "cdu_raw": self.cdu_raw,
            "cdu_span": list(self.cdu_span),
            "author": self.author.to_dict() if self.author else None,
            "edition": self.edition,
            "edition_raw": self.edition_raw,
            "tomo": self.tomo,
            "tomo_raw": self.tomo_raw,
            "volume": self.volume,
            "volume_raw": self.volume_raw,
            "exemplar": self.exemplar,
            "exemplar_raw": self.exemplar_raw,
            "facets": [f.to_dict() for f in self.facets],
            "warnings": list(self.warnings),
            "has_warnings": self.has_warnings,
            "sort_key": self.sort_key,
            "acervo": self.acervo,
            "title": self.title,
            "author_name": self.author_name,
        }


@dataclass(frozen=True)
class ComparisonResult:
    """Resultado completo e didático da comparação entre dois números de chamada."""

    order: int                        # -1 (a < b), 0 (empate), +1 (a > b)
    rule: str                         # colecao | decimal | sinais | auxiliar_conteudo | autor | obra | edicao | tomo | volume | exemplar | empate
    rule_label: str                   # Rótulo legível da regra
    short_reason: str                 # Frase curta (ex.: "lugar (1/9) antes de hífen (-)")
    explanation: str                  # Explicação completa didática
    highlight_a: tuple[int, int]      # Trecho decisivo em a.raw (start, end)
    highlight_b: tuple[int, int]      # Trecho decisivo em b.raw (start, end)
    token_a: str = ""                 # Trecho textual decisivo em A
    token_b: str = ""                 # Trecho textual decisivo em B
    ladder_ranks: Optional[tuple[int, int]] = None  # Ranks na escada se regra == "sinais"

    def to_dict(self) -> dict:
        return {
            "order": self.order,
            "rule": self.rule,
            "rule_label": self.rule_label,
            "short_reason": self.short_reason,
            "explanation": self.explanation,
            "highlight_a": list(self.highlight_a),
            "highlight_b": list(self.highlight_b),
            "token_a": self.token_a,
            "token_b": self.token_b,
            "ladder_ranks": list(self.ladder_ranks) if self.ladder_ranks else None,
        }
