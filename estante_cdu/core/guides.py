"""Guias de estante CDU — nomes das classes principais e subclasses frequentes na BU/UFSC."""

from __future__ import annotations

import re
from typing import Dict, Optional, Tuple


# Classes principais da CDU (0 a 9)
MAIN_CLASSES: Dict[str, str] = {
    "0": "0 · Generalidades, Ciência e Conhecimento",
    "1": "1 · Filosofia e Psicologia",
    "2": "2 · Religião e Teologia",
    "3": "3 · Ciências Sociais",
    "4": "4 · (Classe vaga na CDU atual)",
    "5": "5 · Matemática e Ciências Naturais",
    "6": "6 · Ciências Aplicadas, Medicina e Tecnologia",
    "7": "7 · Arte, Recreação, Entretenimento e Esportes",
    "8": "8 · Linguagem, Linguística e Literatura",
    "9": "9 · Geografia, Biografia e História",
}

# Subclasses mais específicas (prefixo mais longo vence) — inclui notações históricas da BU/UFSC
SUBCLASSES: Tuple[Tuple[str, str], ...] = (
    ("001", "001 · Ciência e conhecimento em geral"),
    ("002", "002 · Documentação, livros e escritos"),
    ("004", "004 · Ciência da Computação e Informática"),
    ("005", "005 · Administração e Gestão"),
    ("007", "007 · Cibernética e Teoria da Informação"),
    ("01", "01 · Bibliografia e Catálogos"),
    ("02", "02 · Biblioteconomia"),
    ("025", "025 · Processamento técnico em bibliotecas"),
    ("030", "030 · Enciclopédias e obras de referência"),
    ("050", "050 · Publicações seriadas"),
    ("06", "06 · Organizações e Associações"),
    ("070", "070 · Jornalismo e Imprensa"),
    ("159.9", "159.9 · Psicologia"),
    ("16", "16 · Lógica e Epistemologia"),
    ("17", "17 · Ética e Filosofia Moral"),
    ("29", "29 · Religiões não cristãs e Mitologia"),
    ("30", "30 · Teorias e Métodos nas Ciências Sociais"),
    ("31", "31 · Demografia, Sociologia e Estatística"),
    ("316", "316 · Sociologia"),
    ("32", "32 · Ciência Política"),
    ("33", "33 · Economia"),
    ("331", "331 · Trabalho e Economia do Trabalho"),
    ("336", "336 · Finanças Públicas"),
    ("338", "338 · Situação Econômica e Desenvolvimento"),
    ("34", "34 · Direito e Jurisprudência"),
    ("342", "342 · Direito Público e Constitucional"),
    ("343", "343 · Direito Penal"),
    ("347", "347 · Direito Civil"),
    ("35", "35 · Administração Pública"),
    ("37", "37 · Educação e Ensino"),
    ("378", "378 · Ensino Superior e Universidades"),
    ("39", "39 · Antropologia Cultural e Folclore"),
    ("502", "502 · Meio Ambiente e Conservação da Natureza"),
    ("51", "51 · Matemática"),
    ("517", "517 · Análise Matemática e Cálculo"),
    ("519", "519 · Estatística e Matemática Computacional"),
    ("52", "52 · Astronomia e Geodésia"),
    ("53", "53 · Física"),
    ("54", "54 · Química"),
    ("547", "547 · Química Orgânica"),
    ("55", "55 · Ciências da Terra e Geologia"),
    ("57", "57 · Ciências Biológicas"),
    ("58", "58 · Botânica"),
    ("59", "59 · Zoologia"),
    ("61", "61 · Ciências Médicas"),
    ("612", "612 · Fisiologia"),
    ("616", "616 · Patologia e Medicina Clínica"),
    ("616.89", "616.89 · Psiquiatria"),
    ("62", "62 · Engenharia e Tecnologia em Geral"),
    ("621", "621 · Engenharia Mecânica, Nuclear e Elétrica"),
    ("621.3", "621.3 · Engenharia Elétrica e Eletrônica"),
    ("622", "622 · Engenharia de Minas"),
    ("624", "624 · Engenharia Civil e Estrutural"),
    ("63", "63 · Agricultura, Silvicultura e Zootecnia"),
    ("65", "65 · Gestão, Comunicação e Indústrias"),
    ("657", "657 · Contabilidade"),
    ("658", "658 · Administração de Empresas"),
    ("66", "66 · Engenharia Química"),
    ("681.3", "681.3 · Computação (notação antiga CDU)"),
    ("71", "71 · Urbanismo e Planejamento Territorial"),
    ("72", "72 · Arquitetura"),
    ("73", "73 · Artes Plásticas e Escultura"),
    ("74", "74 · Desenho e Design"),
    ("75", "75 · Pintura"),
    ("77", "77 · Fotografia"),
    ("78", "78 · Música"),
    ("79", "79 · Cinema, Teatro, Dança e Esportes"),
    ("791", "791 · Cinema"),
    ("796", "796 · Esportes e Educação Física"),
    ("80", "80 · Linguística e Filologia (notação antiga)"),
    ("81", "81 · Linguística e Línguas"),
    ("82", "82 · Literatura"),
    ("82-93", "82-93 · Literatura Infantojuvenil"),
    ("820", "820 · Literatura em Língua Inglesa (CDU antiga)"),
    ("821.134.3", "821.134.3 · Literatura em Língua Portuguesa"),
    ("860", "860 · Literatura em Língua Espanhola (CDU antiga)"),
    ("869.0(81)", "869.0(81) · Literatura Brasileira (CDU antiga BU/UFSC)"),
    ("869.0", "869.0 · Literatura em Língua Portuguesa (CDU antiga BU/UFSC)"),
    ("869.1", "869.1 · Literatura Galega / Portuguesa (subdivisão)"),
    ("90", "90 · Arqueologia e Pré-História"),
    ("91", "91 · Geografia"),
    ("92", "92 · Biografias (notação antiga BU/UFSC)"),
    ("929", "929 · Estudos Biográficos e Genealogia"),
    ("93", "93 · História em Geral"),
    ("94", "94 · História Geral"),
    ("981", "981 · História do Brasil"),
)

# Ordena do prefixo mais longo para o mais curto para casamento preciso
_SORTED_SUBCLASSES = sorted(SUBCLASSES, key=lambda pair: len(pair[0]), reverse=True)


def get_shelf_guide(cdu_raw: str) -> Dict[str, str]:
    """Devolve o guia de estante (classe principal e subclasse específica) para uma notação CDU."""
    s = cdu_raw.strip()
    if not s:
        return {"code": "—", "main_class": "Sem classificação", "label": "Sem classificação"}

    # Auxiliares comuns isolados
    if s[0] in '=("':
        kind_map = {
            "=": "Auxiliar comum de língua (isolado)",
            "(": "Auxiliar comum de forma/lugar/povo (isolado)",
            '"': "Auxiliar comum de tempo (isolado)",
        }
        lbl = kind_map.get(s[0], "Auxiliar comum isolado")
        return {"code": s[0], "main_class": "Auxiliares comuns (antes da classe 0)", "label": lbl}

    # Classe principal (primeiro dígito)
    first_digit = s[0] if s[0].isdigit() else ""
    main_label = MAIN_CLASSES.get(first_digit, "Notação especial / fora da tabela 0–9")

    # Tenta subclasse mais específica
    matched_sub: Optional[str] = None
    for prefix, label in _SORTED_SUBCLASSES:
        if s.startswith(prefix):
            # Verifica fronteira válida para não casar "37" dentro de "378" errado —
            # mas como _SORTED_SUBCLASSES já começa pelos maiores, "378" casa antes de "37".
            # Ainda assim evita que "82" case como prefixo se não for início decimal válido (aqui todo prefixo numérico na CDU É prefixo decimal!).
            matched_sub = label
            break

    return {
        "code": first_digit or "?",
        "main_class": main_label,
        "label": matched_sub or main_label,
    }
