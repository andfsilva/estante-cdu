"""Comparador didático e matematicamente consistente de números de chamada CDU.

Propriedades garantidas:
- Antissimetria: compare(a, b).order == -compare(b, a).order
- Transitividade: pré-ordem total estrita, isomorfa à chave textual `sort_key`
- Explicabilidade: devolve regra, frase curta, explicação completa e os trechos
  exatos (spans) onde as duas etiquetas se separam.
"""

from __future__ import annotations

from functools import cmp_to_key
from typing import Iterable, List, Optional, Sequence, Tuple, Union

from .models import (
    ComparisonResult,
    ParsedCallNumber,
    TOKEN_KIND_LABELS,
    TOKEN_KIND_SHORT,
    Token,
    TokenKind,
)
from .parser import parse_call_number
from .sort_key import _encode_payload


RULE_LABELS: dict[str, str] = {
    "colecao": "Coleção / estante separada",
    "decimal": "Ordem decimal da CDU",
    "sinais": "Escada de sinais da CDU",
    "auxiliar_conteudo": "Conteúdo do mesmo auxiliar",
    "autor": "Notação de autor (Cutter/PHA)",
    "obra": "Marca da obra",
    "edicao": "Edição",
    "tomo": "Tomo",
    "volume": "Volume",
    "exemplar": "Exemplar",
    "empate": "Empate (mesma classificação)",
}


def _cmp_payload(a: str, b: str) -> int:
    """Compara payloads textuais usando exatamente a mesma ordem de `sort_key`."""
    ka = _encode_payload(a)
    kb = _encode_payload(b)
    if ka < kb:
        return -1
    if ka > kb:
        return 1
    return 0


def _slice_safe(text: str, span: Tuple[int, int]) -> str:
    s, e = span
    if s == e:
        return "fim"
    return text[s:e]


def _end_span_of_tokens(
    tokens: Sequence[Token],
    fallback_span: Tuple[int, int],
) -> Tuple[int, int]:
    """Posição pontual do FIM de uma sequência de tokens (para destacar o ponto de término)."""
    if tokens:
        end_pos = tokens[-1].span[1]
        return (end_pos, end_pos)
    return (fallback_span[1], fallback_span[1])


def _compare_token_streams(
    a_raw: str,
    b_raw: str,
    a_tokens: Sequence[Token],
    b_tokens: Sequence[Token],
    a_container_span: Tuple[int, int],
    b_container_span: Tuple[int, int],
    *,
    inside_aux: Optional[TokenKind] = None,
    aux_prefix_a: str = "",
    aux_prefix_b: str = "",
) -> Optional[ComparisonResult]:
    """Compara recursivamente duas sequências de tokens CDU."""
    max_len = max(len(a_tokens), len(b_tokens))
    # Contagem de algarismos consecutivos para frases didáticas ("na 2ª casa decimal")
    digit_pos = 0

    for i in range(max_len):
        has_a = i < len(a_tokens)
        has_b = i < len(b_tokens)

        if has_a and has_b:
            ta = a_tokens[i]
            tb = b_tokens[i]
            ka = ta.kind
            kb = tb.kind

            if ka != kb:
                order = -1 if ka < kb else 1
                first_k, second_k = (ka, kb) if order < 0 else (kb, ka)
                first_tok, second_tok = (ta, tb) if order < 0 else (tb, ta)
                first_raw, second_raw = (a_raw, b_raw) if order < 0 else (b_raw, a_raw)

                first_frag = _slice_safe(first_raw, first_tok.facet_span)
                second_frag = _slice_safe(second_raw, second_tok.facet_span)

                short = f"{TOKEN_KIND_SHORT[first_k]} antes de {TOKEN_KIND_SHORT[second_k]}"
                if inside_aux is not None:
                    rule = "auxiliar_conteudo"
                    ctx = f"Dentro do auxiliar de {TOKEN_KIND_SHORT[inside_aux]}, "
                else:
                    rule = "sinais"
                    ctx = "Pela escada de arquivamento da CDU, "

                explanation = (
                    f"{ctx}{TOKEN_KIND_LABELS[first_k]} ({first_frag}) "
                    f"vem antes de {TOKEN_KIND_LABELS[second_k]} ({second_frag})."
                )
                return ComparisonResult(
                    order=order,
                    rule=rule,
                    rule_label=RULE_LABELS[rule],
                    short_reason=short,
                    explanation=explanation,
                    highlight_a=ta.facet_span,
                    highlight_b=tb.facet_span,
                    token_a=_slice_safe(a_raw, ta.facet_span),
                    token_b=_slice_safe(b_raw, tb.facet_span),
                    ladder_ranks=(int(ka), int(kb)),
                )

            # Mesmo tipo de token!
            if ka == TokenKind.DIGIT:
                digit_pos += 1
                if ta.value != tb.value:
                    order = -1 if ta.value < tb.value else 1
                    first_d, second_d = (ta.value, tb.value) if order < 0 else (tb.value, ta.value)
                    if inside_aux is not None:
                        rule = "auxiliar_conteudo"
                        short = f"no {TOKEN_KIND_SHORT[inside_aux]}: algarismo {first_d} antes de {second_d}"
                        explanation = (
                            f"Ambos trazem o auxiliar {TOKEN_KIND_LABELS[inside_aux]}. "
                            f"Comparando o conteúdo como fração decimal, o algarismo '{first_d}' "
                            f"(em {aux_prefix_a if order < 0 else aux_prefix_b}) vem antes de '{second_d}' "
                            f"(em {aux_prefix_b if order < 0 else aux_prefix_a})."
                        )
                    else:
                        rule = "decimal"
                        short = f"algarismo {first_d} antes de {second_d} (leitura decimal)"
                        explanation = (
                            f"Na CDU os números são lidos algarismo por algarismo, como frações decimais "
                            f"(pontos são apenas separadores visuais). Na posição divergente, "
                            f"'{first_d}' vem antes de '{second_d}'."
                        )
                    return ComparisonResult(
                        order=order,
                        rule=rule,
                        rule_label=RULE_LABELS[rule],
                        short_reason=short,
                        explanation=explanation,
                        highlight_a=ta.span,
                        highlight_b=tb.span,
                        token_a=ta.raw,
                        token_b=tb.raw,
                    )
                continue

            # Reset do contador de dígitos ao passar por um sinal
            digit_pos = 0

            # Facetas delimitadas recursivas
            if ka in (
                TokenKind.BRACKET,
                TokenKind.FORM,
                TokenKind.PLACE,
                TokenKind.RACE,
                TokenKind.TIME,
            ):
                sub = _compare_token_streams(
                    a_raw,
                    b_raw,
                    ta.children,
                    tb.children,
                    ta.span,
                    tb.span,
                    inside_aux=ka,
                    aux_prefix_a=ta.raw,
                    aux_prefix_b=tb.raw,
                )
                if sub is not None:
                    return sub
                continue

            # Extensão alfabética (A/Z) ou notação não-CDU (*)
            if ka in (TokenKind.ALPHA, TokenKind.ASTERISK):
                cmp_v = _cmp_payload(ta.value, tb.value)
                if cmp_v != 0:
                    first_t, second_t = (ta.raw, tb.raw) if cmp_v < 0 else (tb.raw, ta.raw)
                    rule = "auxiliar_conteudo"
                    short = f"{TOKEN_KIND_SHORT[ka]}: '{first_t}' antes de '{second_t}'"
                    explanation = (
                        f"Ambos apresentam {TOKEN_KIND_LABELS[ka]}. "
                        f"Em ordem alfabética, '{first_t}' precede '{second_t}'."
                    )
                    return ComparisonResult(
                        order=cmp_v,
                        rule=rule,
                        rule_label=RULE_LABELS[rule],
                        short_reason=short,
                        explanation=explanation,
                        highlight_a=ta.span,
                        highlight_b=tb.span,
                        token_a=ta.raw,
                        token_b=tb.raw,
                    )
                continue

            # Sinais prefixo simples iguais (+, /, :, ::, =, -, .0, ') -> continua para o próximo token
            continue

        # Um dos lados chegou ao FIM enquanto o outro continua!
        if not has_a and has_b:
            tb = b_tokens[i]
            kb = tb.kind
            # FIM (rank 3) vs kb: '+' (1) e '/' (2) vêm ANTES de FIM; demais vêm DEPOIS!
            order = -1 if TokenKind.END < kb else 1
            ha = _end_span_of_tokens(a_tokens, a_container_span)
            hb = tb.facet_span
            frag_b = _slice_safe(b_raw, hb)

            if order < 0:
                if kb == TokenKind.DIGIT:
                    rule = "auxiliar_conteudo" if inside_aux is not None else "decimal"
                    if inside_aux is not None:
                        short = f"no {TOKEN_KIND_SHORT[inside_aux]}: número mais curto antes da subdivisão ({frag_b})"
                        explanation = (
                            f"Dentro do auxiliar {TOKEN_KIND_LABELS[inside_aux]}, "
                            f"{aux_prefix_a} termina antes de {aux_prefix_b}, que continua com '{frag_b}'. "
                            f"O número mais curto (mais geral) sempre precede suas subdivisões."
                        )
                    else:
                        short = f"número mais curto antes da subdivisão ({frag_b})"
                        explanation = (
                            f"A primeira notação termina aqui, enquanto a segunda acrescenta a subdivisão "
                            f"decimal '{frag_b}'. Na CDU, o número mais curto (mais geral) sempre vem antes."
                        )
                else:
                    rule = "auxiliar_conteudo" if inside_aux is not None else "sinais"
                    short = f"número simples antes de {TOKEN_KIND_SHORT[kb]}"
                    explanation = (
                        f"Na escada da CDU, o número simples (sem acréscimo) vem antes de "
                        f"{TOKEN_KIND_LABELS[kb]} ({frag_b})."
                    )
            else:
                # '+' ou '/' em B vem ANTES do número simples A!
                rule = "auxiliar_conteudo" if inside_aux is not None else "sinais"
                short = f"{TOKEN_KIND_SHORT[kb]} antes de número simples"
                explanation = (
                    f"Na escada da CDU, {TOKEN_KIND_LABELS[kb]} ({frag_b}) abrange mais de um assunto "
                    f"e por isso é mais geral, vindo ANTES do número simples."
                )

            return ComparisonResult(
                order=order,
                rule=rule,
                rule_label=RULE_LABELS[rule],
                short_reason=short,
                explanation=explanation,
                highlight_a=ha,
                highlight_b=hb,
                token_a="fim",
                token_b=frag_b,
                ladder_ranks=(int(TokenKind.END), int(kb)) if rule == "sinais" else None,
            )

        if has_a and not has_b:
            ta = a_tokens[i]
            ka = ta.kind
            order = -1 if ka < TokenKind.END else 1
            ha = ta.facet_span
            hb = _end_span_of_tokens(b_tokens, b_container_span)
            frag_a = _slice_safe(a_raw, ha)

            if order < 0:
                # '+' ou '/' em A vem ANTES do número simples B!
                rule = "auxiliar_conteudo" if inside_aux is not None else "sinais"
                short = f"{TOKEN_KIND_SHORT[ka]} antes de número simples"
                explanation = (
                    f"Na escada da CDU, {TOKEN_KIND_LABELS[ka]} ({frag_a}) abrange mais de um assunto "
                    f"e por isso é mais geral, vindo ANTES do número simples."
                )
            else:
                if ka == TokenKind.DIGIT:
                    rule = "auxiliar_conteudo" if inside_aux is not None else "decimal"
                    if inside_aux is not None:
                        short = f"no {TOKEN_KIND_SHORT[inside_aux]}: número mais curto antes da subdivisão ({frag_a})"
                        explanation = (
                            f"Dentro do auxiliar {TOKEN_KIND_LABELS[inside_aux]}, "
                            f"{aux_prefix_b} termina antes de {aux_prefix_a}, que continua com '{frag_a}'. "
                            f"O número mais curto (mais geral) sempre precede suas subdivisões."
                        )
                    else:
                        short = f"número mais curto antes da subdivisão ({frag_a})"
                        explanation = (
                            f"A segunda notação termina antes, enquanto a primeira acrescenta a subdivisão "
                            f"decimal '{frag_a}'. Na CDU, o número mais curto (mais geral) sempre vem antes."
                        )
                else:
                    rule = "auxiliar_conteudo" if inside_aux is not None else "sinais"
                    short = f"número simples antes de {TOKEN_KIND_SHORT[ka]}"
                    explanation = (
                        f"Na escada da CDU, o número simples (sem acréscimo) vem antes de "
                        f"{TOKEN_KIND_LABELS[ka]} ({frag_a})."
                    )

            return ComparisonResult(
                order=order,
                rule=rule,
                rule_label=RULE_LABELS[rule],
                short_reason=short,
                explanation=explanation,
                highlight_a=ha,
                highlight_b=hb,
                token_a=frag_a,
                token_b="fim",
                ladder_ranks=(int(ka), int(TokenKind.END)) if rule == "sinais" else None,
            )

    return None


def _compare_decimal_digits(da: str, db: str) -> Tuple[int, int]:
    """Compara dois números Cutter/PHA como frações decimais; retorna (ordem, índice_divergência)."""
    min_len = min(len(da), len(db))
    for idx in range(min_len):
        if da[idx] != db[idx]:
            return (-1 if da[idx] < db[idx] else 1), idx
    if len(da) != len(db):
        return (-1 if len(da) < len(db) else 1), min_len
    return 0, min_len


def compare_call_numbers(
    a_input: Union[str, ParsedCallNumber],
    b_input: Union[str, ParsedCallNumber],
) -> ComparisonResult:
    """Compara dois números de chamada conforme as regras completas da estante CDU."""
    a = parse_call_number(a_input) if isinstance(a_input, str) else a_input
    b = parse_call_number(b_input) if isinstance(b_input, str) else b_input

    # 1. Coleção (estantes separadas: Acervo Geral primeiro, depois ordem alfabética)
    col_a = a.collection.upper()
    col_b = b.collection.upper()
    if col_a != col_b:
        if not col_a:
            order = -1
        elif not col_b:
            order = 1
        else:
            order = _cmp_payload(col_a, col_b)

        ha = a.collection_span if a.collection_span else (len(a.raw), len(a.raw))
        hb = b.collection_span if b.collection_span else (len(b.raw), len(b.raw))
        first_sec, second_sec = (
            (a.section_label, b.section_label) if order < 0 else (b.section_label, a.section_label)
        )
        return ComparisonResult(
            order=order,
            rule="colecao",
            rule_label=RULE_LABELS["colecao"],
            short_reason=f"{first_sec} antes de {second_sec}",
            explanation=(
                f"Marcas de coleção separam estantes físicas distintas. "
                f"{first_sec} vem antes de {second_sec}."
            ),
            highlight_a=ha,
            highlight_b=hb,
            token_a=a.section_label,
            token_b=b.section_label,
        )

    # 2. Notação CDU (tokenizada conforme escada de arquivamento)
    cdu_res = _compare_token_streams(
        a.raw,
        b.raw,
        a.tokens,
        b.tokens,
        a.cdu_span,
        b.cdu_span,
    )
    if cdu_res is not None:
        return cdu_res

    # 3. Notação de autor (Cutter/PHA) + marca da obra
    if a.author is None and b.author is not None:
        return ComparisonResult(
            order=-1,
            rule="autor",
            rule_label=RULE_LABELS["autor"],
            short_reason=f"sem notação de autor antes de {b.author.raw}",
            explanation=(
                f"A CDU é idêntica. O item sem notação de autor precede o item "
                f"com notação de autor '{b.author.raw}'."
            ),
            highlight_a=(a.cdu_span[1], a.cdu_span[1]),
            highlight_b=b.author.span,
            token_a="(sem autor)",
            token_b=b.author.raw,
        )
    if a.author is not None and b.author is None:
        return ComparisonResult(
            order=1,
            rule="autor",
            rule_label=RULE_LABELS["autor"],
            short_reason=f"sem notação de autor antes de {a.author.raw}",
            explanation=(
                f"A CDU é idêntica. O item sem notação de autor precede o item "
                f"com notação de autor '{a.author.raw}'."
            ),
            highlight_a=a.author.span,
            highlight_b=(b.cdu_span[1], b.cdu_span[1]),
            token_a=a.author.raw,
            token_b="(sem autor)",
        )
    if a.author is not None and b.author is not None:
        # 3a. Letra do autor em ordem alfabética
        if a.author.letter != b.author.letter:
            order = _cmp_payload(a.author.letter, b.author.letter)
            first_l, second_l = (
                (a.author.letter, b.author.letter) if order < 0 else (b.author.letter, a.author.letter)
            )
            return ComparisonResult(
                order=order,
                rule="autor",
                rule_label=RULE_LABELS["autor"],
                short_reason=f"autor: letra {first_l} antes de {second_l}",
                explanation=(
                    f"Com a mesma CDU, desempata-se pela notação de autor (Cutter/PHA). "
                    f"Em ordem alfabética, '{first_l}' vem antes de '{second_l}'."
                ),
                highlight_a=a.author.letter_span,
                highlight_b=b.author.letter_span,
                token_a=a.author.letter,
                token_b=b.author.letter,
            )

        # 3b. Número do autor lido como fração DECIMAL (A474 < A48; R175 < R788)
        d_order, d_idx = _compare_decimal_digits(a.author.digits, b.author.digits)
        if d_order != 0:
            da, db = a.author.digits, b.author.digits
            ha = (
                (a.author.digits_span[0] + d_idx, a.author.digits_span[0] + d_idx + 1)
                if d_idx < len(da)
                else (a.author.digits_span[1], a.author.digits_span[1])
            )
            hb = (
                (b.author.digits_span[0] + d_idx, b.author.digits_span[0] + d_idx + 1)
                if d_idx < len(db)
                else (b.author.digits_span[1], b.author.digits_span[1])
            )
            first_au, second_au = (a.author, b.author) if d_order < 0 else (b.author, a.author)
            if d_idx < len(da) and d_idx < len(db):
                ch_first = first_au.digits[d_idx]
                ch_second = second_au.digits[d_idx]
                short = f"autor decimal: {ch_first} (em {first_au.letter}{first_au.digits}) antes de {ch_second} (em {second_au.letter}{second_au.digits})"
                explanation = (
                    f"Os números de Cutter/PHA são lidos algarismo por algarismo, como decimais "
                    f"(0,{first_au.digits} < 0,{second_au.digits}). Na {d_idx + 1}ª casa, '{ch_first}' "
                    f"vem antes de '{ch_second}', por isso {first_au.raw} precede {second_au.raw}."
                )
            else:
                short = f"autor decimal: {first_au.letter}{first_au.digits} antes de {second_au.letter}{second_au.digits}"
                explanation = (
                    f"Os números de Cutter/PHA são lidos como decimais: o número mais curto "
                    f"({first_au.letter}{first_au.digits}) vem antes de {second_au.letter}{second_au.digits}."
                )
            return ComparisonResult(
                order=d_order,
                rule="autor",
                rule_label=RULE_LABELS["autor"],
                short_reason=short,
                explanation=explanation,
                highlight_a=ha,
                highlight_b=hb,
                token_a=_slice_safe(a.raw, ha),
                token_b=_slice_safe(b.raw, hb),
            )

        # 3c. Marca da obra (vazia primeiro, depois alfabética)
        if a.author.work != b.author.work:
            order = _cmp_payload(a.author.work, b.author.work)
            first_w, second_w = (
                (a.author.work, b.author.work) if order < 0 else (b.author.work, a.author.work)
            )
            if not first_w:
                short = f"marca da obra vazia antes de '{second_w}'"
                explanation = (
                    f"Mesma CDU e mesma notação de autor ({a.author.letter}{a.author.digits}). "
                    f"Sem marca da obra vem antes da marca '{second_w}'."
                )
            else:
                short = f"marca da obra '{first_w}' antes de '{second_w}'"
                explanation = (
                    f"Mesma CDU e mesma notação de autor ({a.author.letter}{a.author.digits}). "
                    f"A marca da obra desempata em ordem alfabética: '{first_w}' antes de '{second_w}'."
                )
            return ComparisonResult(
                order=order,
                rule="obra",
                rule_label=RULE_LABELS["obra"],
                short_reason=short,
                explanation=explanation,
                highlight_a=a.author.work_span,
                highlight_b=b.author.work_span,
                token_a=a.author.work or "(vazia)",
                token_b=b.author.work or "(vazia)",
            )

    # 4. Edição (numérica; sem indicação = 1ª)
    if a.edition != b.edition:
        order = -1 if a.edition < b.edition else 1
        first_e, second_e = (a.edition, b.edition) if order < 0 else (b.edition, a.edition)
        first_raw = a.edition_raw if order < 0 else b.edition_raw
        second_raw = b.edition_raw if order < 0 else a.edition_raw
        ha = a.edition_span if a.edition_span else (len(a.raw), len(a.raw))
        hb = b.edition_span if b.edition_span else (len(b.raw), len(b.raw))
        lbl_first = f"{first_e}ª ed." + (" (sem indicação)" if not first_raw else "")
        lbl_second = f"{second_e}ª ed." + (" (sem indicação)" if not second_raw else "")
        return ComparisonResult(
            order=order,
            rule="edicao",
            rule_label=RULE_LABELS["edicao"],
            short_reason=f"{lbl_first} antes de {lbl_second}",
            explanation=(
                f"Mesma classificação, autor e obra. As edições são ordenadas numericamente "
                f"(sem indicação equivale à 1ª ed.): {lbl_first} vem antes de {lbl_second}."
            ),
            highlight_a=ha,
            highlight_b=hb,
            token_a=a.edition_raw or "1ª ed. (implícita)",
            token_b=b.edition_raw or "1ª ed. (implícita)",
        )

    # 5. Tomo (numérico)
    if a.tomo != b.tomo:
        order = -1 if a.tomo < b.tomo else 1
        first_t, second_t = (a.tomo, b.tomo) if order < 0 else (b.tomo, a.tomo)
        ha = a.tomo_span if a.tomo_span else (len(a.raw), len(a.raw))
        hb = b.tomo_span if b.tomo_span else (len(b.raw), len(b.raw))
        lbl_f = "sem tomo" if first_t == 0 else f"tomo {first_t}"
        lbl_s = f"tomo {second_t}"
        return ComparisonResult(
            order=order,
            rule="tomo",
            rule_label=RULE_LABELS["tomo"],
            short_reason=f"{lbl_f} antes de {lbl_s}",
            explanation=f"Mesma obra e edição. Desempate numérico por tomo: {lbl_f} antes de {lbl_s}.",
            highlight_a=ha,
            highlight_b=hb,
            token_a=a.tomo_raw or "(sem tomo)",
            token_b=b.tomo_raw or "(sem tomo)",
        )

    # 6. Volume (numérico)
    if a.volume != b.volume:
        order = -1 if a.volume < b.volume else 1
        first_v, second_v = (a.volume, b.volume) if order < 0 else (b.volume, a.volume)
        ha = a.volume_span if a.volume_span else (len(a.raw), len(a.raw))
        hb = b.volume_span if b.volume_span else (len(b.raw), len(b.raw))
        lbl_f = "sem volume" if first_v == 0 else f"volume {first_v}"
        lbl_s = f"volume {second_v}"
        return ComparisonResult(
            order=order,
            rule="volume",
            rule_label=RULE_LABELS["volume"],
            short_reason=f"{lbl_f} antes de {lbl_s}",
            explanation=f"Mesma obra e edição. Desempate numérico por volume: {lbl_f} antes de {lbl_s}.",
            highlight_a=ha,
            highlight_b=hb,
            token_a=a.volume_raw or "(sem volume)",
            token_b=b.volume_raw or "(sem volume)",
        )

    # 7. Exemplar (numérico)
    if a.exemplar != b.exemplar:
        order = -1 if a.exemplar < b.exemplar else 1
        first_x, second_x = (a.exemplar, b.exemplar) if order < 0 else (b.exemplar, a.exemplar)
        ha = a.exemplar_span if a.exemplar_span else (len(a.raw), len(a.raw))
        hb = b.exemplar_span if b.exemplar_span else (len(b.raw), len(b.raw))
        lbl_f = "sem exemplar (ex. 1)" if first_x == 0 else f"exemplar {first_x}"
        lbl_s = f"exemplar {second_x}"
        return ComparisonResult(
            order=order,
            rule="exemplar",
            rule_label=RULE_LABELS["exemplar"],
            short_reason=f"{lbl_f} antes de {lbl_s}",
            explanation=(
                f"Mesma obra, edição e volume. Desempate numérico por exemplar: "
                f"{lbl_f} antes de {lbl_s}."
            ),
            highlight_a=ha,
            highlight_b=hb,
            token_a=a.exemplar_raw or "(sem ex.)",
            token_b=b.exemplar_raw or "(sem ex.)",
        )

    # 8. Empate total
    return ComparisonResult(
        order=0,
        rule="empate",
        rule_label=RULE_LABELS["empate"],
        short_reason="empate — mesma posição na estante",
        explanation=(
            "Todos os elementos do número de chamada são equivalentes. "
            "Os dois livros ficam lado a lado na mesma posição da estante."
        ),
        highlight_a=(0, len(a.raw)),
        highlight_b=(0, len(b.raw)),
        token_a=a.display,
        token_b=b.display,
    )


def sort_call_numbers(items: Iterable[Union[str, ParsedCallNumber]]) -> List[ParsedCallNumber]:
    """Ordena uma coleção de números de chamada usando a chave equivalente ao comparador."""
    parsed = [parse_call_number(x) if isinstance(x, str) else x for x in items]
    return sorted(parsed, key=lambda item: item.sort_key)


def sort_with_comparator(items: Iterable[Union[str, ParsedCallNumber]]) -> List[ParsedCallNumber]:
    """Ordena usando diretamente `compare_call_numbers` (útil para validar equivalência)."""
    parsed = [parse_call_number(x) if isinstance(x, str) else x for x in items]
    return sorted(parsed, key=cmp_to_key(lambda x, y: compare_call_numbers(x, y).order))
