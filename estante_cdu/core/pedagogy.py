"""Conteúdo pedagógico, gerador de exercícios em níveis e referências ABNT da Estante CDU."""

from __future__ import annotations

import random
from typing import Dict, List, Optional

from .comparator import RULE_LABELS, compare_call_numbers, sort_call_numbers
from .parser import parse_call_number
from .shelf import audit_shelf


# ---------------------------------------------------------------------------
# 1. Lições curtas com exemplos reais da BU/UFSC
# ---------------------------------------------------------------------------

LESSONS: List[Dict] = [
    {
        "id": "ler-etiqueta",
        "order": 1,
        "title": "1. Como ler a etiqueta da lombada",
        "duration": "3 min",
        "summary": "Entenda cada pedaço do número de chamada usando o exemplo real de Vidas secas na BU/UFSC.",
        "hero_example": {
            "call_number": "869.0(81)-31 R175v 84.ed.",
            "acervo": "181294",
            "title": "Vidas secas — Graciliano Ramos",
            "parts": [
                {"text": "869.0", "facet": "main", "meaning": "Assunto principal: Literatura em língua portuguesa (notação histórica da CDU usada na BU/UFSC)"},
                {"text": "(81)", "facet": "place", "meaning": "Auxiliar de lugar: Brasil"},
                {"text": "-31", "facet": "hyphen", "meaning": "Auxiliar analítico de hífen: Romance"},
                {"text": "R175", "facet": "author", "meaning": "Notação de autor (Tabela PHA/Cutter): R + 175 para Ramos, Graciliano"},
                {"text": "v", "facet": "author", "meaning": "Marca da obra: primeira letra significativa do título (Vidas secas)"},
                {"text": "84.ed.", "facet": "edition", "meaning": "Edição da obra (84ª edição)"},
            ],
        },
        "paragraphs": [
            "O número de chamada é o endereço do livro na estante. Na Biblioteca Universitária da UFSC, ele é lido de cima para baixo na etiqueta da lombada (ou da esquerda para a direita no catálogo) sempre na mesma ordem de desempate:",
            "1º Coleção (ex.: /R ou CE separam estantes inteiras; o Acervo Geral vem primeiro) → 2º Classificação CDU (assunto e auxiliares) → 3º Notação de autor + marca da obra → 4º Edição → 5º Tomo → 6º Volume → 7º Exemplar.",
            "Um elemento só entra para desempatar quando TODOS os anteriores forem exatamente iguais.",
        ],
        "tip": "Se dois livros tiverem exatamente a mesma etiqueta (como três romances diferentes de Machado de Assis em 869.0(81)-31 A848m), há empate: eles ficam juntos na mesma posição.",
    },
    {
        "id": "percorrer-estante",
        "order": 2,
        "title": "2. Como percorrer as estantes",
        "duration": "2 min",
        "summary": "O sentido físico de leitura e guarda nas estantes da biblioteca.",
        "paragraphs": [
            "Nas estantes da biblioteca, os livros seguem sempre o mesmo fluxo de leitura de uma página:",
            "• Dentro de cada prateleira: da ESQUERDA para a DIREITA (do menor número para o maior).",
            "• Dentro de cada módulo (coluna de prateleiras): de CIMA para BAIXO — termina a prateleira de cima, desce para a prateleira logo abaixo na mesma coluna.",
            "• Ao terminar a última prateleira de baixo da coluna: sobe para o topo da coluna seguinte (à direita), formando um movimento em zigue-zague vertical.",
            "• Estantes separadas por coleção: obras de Referência (/R), Coleções Especiais (CE) e IBGE ficam em setores próprios — nunca misture /R no meio do Acervo Geral.",
        ],
        "visual_flow": [
            "Prateleira 1:  [004] → [159.9] → [16]",
            "Prateleira 2:  [37]  → [37(81)] → [378]",
            "Prateleira 3:  [517] → [616.89] → [62]",
            "Próxima coluna (topo): [621.3] → [7] → [869.0]",
        ],
        "tip": "Antes de encaixar um livro no início ou fim de uma prateleira, confira sempre o último livro da prateleira de cima ou o primeiro da prateleira de baixo.",
    },
    {
        "id": "cdu-decimal",
        "order": 3,
        "title": "3. A CDU é decimal, não número inteiro",
        "duration": "3 min",
        "summary": "Por que 616.89 vem ANTES de 62 e por que os pontos são só ajuda visual.",
        "paragraphs": [
            "Este é o erro número 1 de quem começa em biblioteca: ler 616.89 como 'seiscentos e dezesseis' e achar que vem depois de 62 ('sessenta e dois').",
            "Na CDU, TODO número principal é uma fração decimal imaginária com '0,' na frente: pense em 0,61689 e 0,62. Comparando casa por casa da esquerda para a direita: o 1º algarismo é igual (6 = 6), mas no 2º algarismo 1 < 2 — logo 616.89 vem ANTES de 62!",
            "Os pontos a cada três algarismos (como em 616.89 ou 621.3) não têm valor matemático: servem apenas para descansar o olho na leitura.",
            "Se um número termina antes do outro e todos os algarismos iniciais empatam (como 62 e 621.3), o número mais curto (mais geral) vem sempre primeiro.",
        ],
        "examples": ["004", "1", "159.9", "16", "616.89", "62", "621.3", "7"],
        "tip": "Truque rápido: compare dígito por dígito como se fossem palavras no dicionário — '61689' vem antes de '62' assim como 'baia' vem antes de 'boca'.",
    },
    {
        "id": "escada-sinais",
        "order": 4,
        "title": "4. A escada de sinais da CDU",
        "duration": "5 min",
        "summary": "A ordem do mais geral para o mais específico, ilustrada com livros reais da classe 37 (Educação).",
        "paragraphs": [
            "Quando dois livros começam com o mesmo número (por exemplo, 37 — Educação), o que decide a ordem é o sinal que aparece logo depois. A CDU organiza esses sinais do mais abrangente (geral) para o mais específico:",
            "• Antes do número simples vêm APENAS '+' (soma de assuntos) e '/' (extensão contínua), porque abrangem mais de um assunto.",
            "• Depois do número simples (FIM) vêm os sinais que restringem o assunto: ':' → '::' → '[ ]' → '=' (língua) → '(0…)' (forma) → '(1/9)' (lugar) → '(=…)' (povo) → '\"…\"' (tempo) → '*' → 'A/Z' (nome) → '-' (hífen) → '.0' (ponto-zero) → ''' (apóstrofo) → algarismo seguinte (subdivisão).",
            "• Se os dois livros têm o MESMO auxiliar (ex.: 37(81) e 37(816.4)), compare o conteúdo dentro dele usando exatamente as mesmas regras!",
            "• Auxiliares comuns isolados (como =112.2 ou (81) sem número antes) vêm antes de qualquer número principal 0–9.",
        ],
        "examples": [
            "37",
            "37:321",
            "37::007",
            "37(091)",
            "37(81)",
            "37(816.4)",
            "37(=82)",
            "37MARX",
            "37-053.2",
            "37.01",
            "37.015.3",
            "378",
        ],
        "tip": "Repare na classe 869.0 (Literatura em língua portuguesa na BU/UFSC): 869.0(81)-31 (romance brasileiro) vem ANTES de 869.0-31 (romance em geral), porque lugar (1/9) vem antes de hífen (-) na escada!",
    },
    {
        "id": "autor-obra",
        "order": 5,
        "title": "5. Notação de autor e marca da obra",
        "duration": "4 min",
        "summary": "Números Cutter/PHA também são decimais — veja na prática com os romances de Machado de Assis.",
        "paragraphs": [
            "Quando dois livros têm exatamente a mesma CDU, passamos para a segunda linha da etiqueta: a notação de autor (Tabela Cutter-Sanborn ou Tabela PHA) seguida da marca da obra (geralmente a inicial do título).",
            "1. Letra inicial do sobrenome em ordem alfabética (A antes de B; M antes de R).",
            "2. Os algarismos do autor TAMBÉM são lidos como fração decimal! Por isso A474 vem ANTES de A48 (0,474 < 0,48), e A48 vem ANTES de A5a (0,48 < 0,5).",
            "3. Se letra e número empatam (mesmo autor), a marca da obra desempata: sem letra (vazia) vem primeiro, depois ordem alfabética (a, b, c, …, q, r).",
        ],
        "examples": [
            "82-93 A474",
            "82-93 A474f",
            "82-93 A48",
            "82-93 A5a",
            "82-93 B12",
        ],
        "machado_real": [
            {"call": "869.0(81)-31 A848c", "title": "Casa Velha"},
            {"call": "869.0(81)-31 A848d", "title": "Dom Casmurro"},
            {"call": "869.0(81)-31 A848e", "title": "Esaú e Jacó"},
            {"call": "869.0(81)-31 A848h", "title": "Helena / Iaiá Garcia"},
            {"call": "869.0(81)-31 A848m", "title": "A mão e a luva / Memorial de Aires / Memórias póstumas de Brás Cubas (empate real!)"},
            {"call": "869.0(81)-31 A848q", "title": "Quincas Borba"},
            {"call": "869.0(81)-31 A848r", "title": "Ressurreição"},
        ],
        "tip": "Na BU/UFSC, 869.0(81)-31 A848m classifica três romances diferentes de Machado de Assis (Mão e a luva, Memorial de Aires e Memórias póstumas) — todos empatam e ficam agrupados juntos!",
    },
    {
        "id": "edicao-volume",
        "order": 6,
        "title": "6. Edição, tomo, volume e exemplar",
        "duration": "3 min",
        "summary": "Ordem numérica (84.ed. antes de 106.ed.) com as edições reais de Vidas secas na BU/UFSC.",
        "paragraphs": [
            "Ao contrário da CDU e do número de autor, edição, tomo, volume e exemplar são lidos como NÚMEROS INTEIROS normais: a 2ª edição vem antes da 10ª, e a 84ª edição vem antes da 106ª.",
            "• Convenção de desempate adotada na ferramenta: Edição → Tomo → Volume → Exemplar.",
            "• Quando não há indicação de edição na etiqueta, considera-se 1ª edição (vem antes da 2.ed.).",
            "• Na BU/UFSC, o clássico Vidas secas (869.0(81)-31 R175v) possui exemplares sem indicação (1ª) e nas edições 84, 89, 106, 107, 110, 111, 112, 113 e 130 — todas enfileiradas em ordem numérica crescente.",
        ],
        "examples": [
            "869.0(81)-31 R175v",
            "869.0(81)-31 R175v 84.ed.",
            "869.0(81)-31 R175v 89.ed.",
            "869.0(81)-31 R175v 106.ed.",
            "869.0(81)-31 R175v 107.ed.",
            "869.0(81)-31 R175v 110.ed.",
            "869.0(81)-31 R175v 111.ed.",
            "869.0(81)-31 R175v 112.ed.",
            "869.0(81)-31 R175v 113.ed.",
            "869.0(81)-31 R175v 130.ed.",
        ],
        "tip": "Atenção: algumas bibliotecas universitárias brasileiras ordenam edições pelo ano de publicação (como registra Santos, 2011). Esta ferramenta usa o número da edição impresso na etiqueta.",
    },
    {
        "id": "boas-praticas",
        "order": 7,
        "title": "7. Boas práticas: carrinho, leitura de estante e conservação",
        "duration": "3 min",
        "summary": "Como manusear e guardar livros sem danificar lombadas e encadernações.",
        "paragraphs": [
            "Ordenar bem não basta: a rotina de guarda também protege o acervo físico para gerações de estudantes.",
            "• Pré-ordene o carrinho: antes de sair pelas estantes, separe por coleção (/R, CE, Acervo Geral) e coloque o carrinho inteiro em ordem CDU. Isso reduz pela metade o tempo de guarda e evita erros.",
            "• Faça leitura periódica de estante: passe os olhos etiqueta por etiqueta da esquerda para a direita. Um livro deslocado em uma biblioteca com 200 mil volumes é, na prática, um livro perdido.",
            "• Nunca puxe o livro pela coifa (borda superior da lombada): isso rasga o topo da encadernação. Empurre suavemente os dois livros vizinhos um pouco para trás e segure o livro desejado pelo MEIO da lombada.",
            "• Livros sempre em pé, apoiados por bibliocanto: nem inclinados (o que empena a costura e a capa) nem comprimidos a ponto de exigir força para retirar.",
            "• Separe imediatamente para reparo: lombada descolando, cadernos soltos, páginas rasgadas, etiqueta ilegível ou sinais de umidade/fungos não devem voltar à estante — encaminhe ao setor de conservação e restauro.",
        ],
        "tip": "Fontes de conservação preventiva: National Park Service (Conserve O Gram 19/18), American Museum of Natural History e Metropolitan Museum of Art.",
    },
]


# ---------------------------------------------------------------------------
# 2. Referências em ABNT (com o que cada fonte sustenta) + convenções sem fonte
# ---------------------------------------------------------------------------

REFERENCES_ABNT: Dict[str, List[Dict]] = {
    "normas_e_fontes": [
        {
            "citation": "BRITISH STANDARDS INSTITUTION. PD 1000:2003: Universal Decimal Classification: abridged edition. London: BSI, 2003. Seção 7.2 e Seção 8 (Filing order).",
            "sustains": "Sustenta a ordem canônica de arquivamento (escada de sinais da CDU), o posicionamento de '+' e '/' antes do número simples, a sequência dos auxiliares comuns e analíticos e a precedência de auxiliares comuns isolados.",
        },
        {
            "citation": "UNIVERSIDADE DE SÃO PAULO. Sistema Integrado de Bibliotecas. CDU para alunos: guia de ordenação. São Paulo: SIBi/USP, [s.d.].",
            "sustains": "Sustenta a didática da leitura decimal dos números principais e exemplos práticos de arquivamento em bibliotecas universitárias brasileiras.",
        },
        {
            "citation": "CUTTER, Charles Ammi. Explanation of the alphabetic-order marks (two-figure tables). Northampton: Herald Job Print, [19--].",
            "sustains": "Sustenta a regra fundamental de que os algarismos da notação de autor são lidos como frações decimais (ex.: A474 antes de A48; R175 antes de R788), e não como inteiros.",
        },
        {
            "citation": "CUTTER, Charles Ammi; SANBORN, Kate E. Tabela de Cutter-Sanborn (três algarismos). Ed. brasileira. São Paulo: [s.n.], 1962.",
            "sustains": "Sustenta a estrutura das notações de autor com letra inicial e três algarismos decimais usadas em catálogos brasileiros.",
        },
        {
            "citation": "PRADO, Heloísa de Almeida. Tabela PHA: para individualizar os autores dentro das diversas classes de assunto, isto é, dentro dos mesmos números de classificação. 3. ed. rev. São Paulo: T. A. Queiroz, 1984.",
            "sustains": "Sustenta o padrão de notação de autor adotado amplamente em bibliotecas brasileiras (incluindo a BU/UFSC), seguindo a mesma lógica decimal de Cutter.",
        },
        {
            "citation": "UNIVERSIDADE FEDERAL DO CEARÁ. Sistema de Bibliotecas. Nota técnica sobre a aplicação da Tabela PHA. Fortaleza: BU/UFC, [s.d.].",
            "sustains": "Sustenta a equivalência dos princípios de ordenação decimal entre a Tabela PHA e a tabela de Cutter-Sanborn na organização de estantes.",
        },
        {
            "citation": "SANTOS, Fabrício José Nascimento dos. O número de chamada: da teoria à prática nas bibliotecas universitárias. Vitória: UFES, 2011.",
            "sustains": "Sustenta o panorama de elementos do número de chamada e documenta variações de práticas locais entre bibliotecas brasileiras (por exemplo, unidades que ordenam edições pelo ano em vez do número da edição).",
        },
        {
            "citation": "NATIONAL PARK SERVICE (EUA). Conserve O Gram 19/18: How to care for bound archival materials. Washington, DC: NPS Museum Management Program, 1996.",
            "sustains": "Sustenta as orientações de manuseio seguro (retirar segurando pelo meio da lombada, jamais puxando pela coifa) e guarda vertical com suporte adequado.",
        },
        {
            "citation": "AMERICAN MUSEUM OF NATURAL HISTORY. Research Library. Care and handling of library materials. New York: AMNH, [s.d.].",
            "sustains": "Sustenta as boas práticas de armazenamento vertical com bibliocanto, controle de pressão na prateleira e triagem de volumes danificados para reparo.",
        },
        {
            "citation": "THE METROPOLITAN MUSEUM OF ART. Thomas J. Watson Library. Book handling guidelines. New York: The Met, [s.d.].",
            "sustains": "Sustenta as recomendações de transporte em carrinho, proteção das encadernações e manuseio preventivo na rotina de guarda.",
        },
        {
            "citation": "UNIVERSIDADE FEDERAL DE SANTA CATARINA. Biblioteca Universitária. Dados abertos da catalogação (all-edited-records.mrc.tar.xz). Florianópolis: DECTI/BU/UFSC, 2026. Disponível em: https://decti.bu.ufsc.br/catalogacao/dados-abertos/.",
            "sustains": "Fornece o catálogo real em formato ISO 2709 (~290 mil registros, ~208 mil livros CDU), os exemplos reais da BU/UFSC (notações antigas como 869.0, =690, 92NOME, Vidas secas, Machado de Assis) e o índice offline acervo → etiqueta.",
        },
        {
            "citation": "UNIVERSIDADE FEDERAL DE SANTA CATARINA. Biblioteca Universitária. API pública e REST do sistema Pergamum (v11.1.3). Florianópolis: BU/UFSC, 2026. Disponível em: https://pergamum.ufsc.br/pergamumweb_api/swagger-ui.html.",
            "sustains": "Sustenta a consulta ao vivo de etiquetas e situação dos exemplares por número de acervo e a arquitetura preparada para futura leitura do código de exemplar.",
        },
        {
            "citation": "UNIVERSIDADE FEDERAL DE SANTA CATARINA. Biblioteca Universitária; AGÊNCIA DE COMUNICAÇÃO (AGECOM). Manual de Identidade Visual da Biblioteca Universitária da UFSC. Florianópolis: BU/UFSC, jul. 2020. Disponível em: https://repositorio.ufsc.br/handle/123456789/217556.",
            "sustains": "Sustenta o sistema cromático (#007ac3 e #ffd400 sobre fundo claro), a tipografia institucional (família Cabin), o uso fiel do símbolo gráfico e a área de proteção aplicados na interface.",
        },
    ],
    "para_aprofundar": [
        {
            "citation": "McILWAINE, Ia C. Guia para utilização da CDU: um guia introdutório para o uso e aplicação da Classificação Decimal Universal. Tradução de Gercina Ângela Borém Lima. Brasília, DF: IBICT, 1998.",
            "sustains": "Referência clássica em português para aprofundamento na sintaxe, nas tabelas auxiliares e na teoria da CDU.",
        },
        {
            "citation": "ORTEGA, Cristina Dotta; SILVA, Fabiano Couto Corrêa da; SANTOS, Plácida Leopoldina Ventura Amorim da Costa. Organização da informação em bibliotecas universitárias: estudos sobre classificação e número de chamada. In: ENCONTRO NACIONAL DE PESQUISA EM CIÊNCIA DA INFORMAÇÃO (ENANCIB), 2016.",
            "sustains": "Aprofundamento teórico sobre a função do número de chamada como instrumento de mediação e localização física em bibliotecas universitárias.",
        },
    ],
    "convencoes_sem_fonte": [
        {
            "convention": "Edição sem indicação equivale à 1ª edição",
            "detail": "Quando a etiqueta não traz '1.ed.' (caso padrão da catalogação), a ferramenta atribui edição = 1, colocando-a antes de '2.ed.' e em empate com '1.ed.'. Não há norma publicada universal obrigando esse tratamento; trata-se de convenção operacional explícita da ferramenta.",
        },
        {
            "convention": "Ordem de desempate final: Edição → Tomo → Volume → Exemplar",
            "detail": "A sequência exata entre esses quatro subelementos varia entre manuais internos de bibliotecas (algumas ordenam por ano ou priorizam volume antes de edição). Esta ferramenta fixa a ordem numérica Edição → Tomo → Volume → Exemplar.",
        },
        {
            "convention": "Marca da obra vazia vem antes de qualquer letra",
            "detail": "Ex.: '82-93 A474' precede '82-93 A474f'. É uma extensão natural do princípio 'mais curto antes do mais longo', adotada como convenção explícita.",
        },
        {
            "convention": "Marcas de coleção separam estantes (Acervo Geral primeiro, depois ordem alfabética)",
            "detail": "Ex.: Acervo Geral antes de CE, IBGE e /R. A disposição física das coleções especiais depende da planta de cada unidade da BU/UFSC; na ferramenta, elas são agrupadas em seções separadas e ordenadas alfabeticamente após o Acervo Geral.",
        },
    ],
}


# ---------------------------------------------------------------------------
# 3. Banco de exercícios em 3 níveis (Iniciante, Intermediário, Avançado)
# ---------------------------------------------------------------------------

_PAIRS_BY_LEVEL: Dict[int, List[tuple[str, str, str]]] = {
    # Nível 1: Decimal, número curto vs longo, autor simples, edição numérica
    1: [
        ("616.89", "62", "decimal"),
        ("159.9", "16", "decimal"),
        ("004", "1", "decimal"),
        ("62", "621.3", "decimal"),
        ("37", "378", "decimal"),
        ("82-93 A474", "82-93 B12", "autor"),
        ("82-93 A474", "82-93 A48", "autor"),
        ("82-93 A48", "82-93 A5a", "autor"),
        ("82-93 A474", "82-93 A474f", "obra"),
        ("869.0(81)-31 A848d", "869.0(81)-31 A848m", "obra"),
        ("869.0(81)-31 R175v 84.ed.", "869.0(81)-31 R175v 106.ed.", "edicao"),
        ("34 S586d", "34 S586d 2.ed.", "edicao"),
        ("34 S586d 2.ed.", "34 S586d 10.ed.", "edicao"),
        ("517.1 S849c 2.ed.", "517.1 S849c 6.ed.", "edicao"),
        ("025.3 B582b", "025.3 B582b /R", "colecao"),
    ],
    # Nível 2: Escada de sinais comuns, auxiliares recursivos, literatura 869.0, volume/exemplar
    2: [
        ("002+02", "002", "sinais"),
        ("002/005", "002", "sinais"),
        ("002+02", "002/005", "sinais"),
        ("002", "002:63", "sinais"),
        ("002:63", "002=690", "sinais"),
        ("002(05)", "002(81)", "sinais"),
        ("002(81)", '002"19"', "sinais"),
        ("37(091)", "37(81)", "sinais"),
        ("37(81)", "37(816.4)", "auxiliar_conteudo"),
        ("37(81)", "37-053.2", "sinais"),
        ("37-053.2", "37.01", "sinais"),
        ("37.01", "37.015.3", "decimal"),
        ("869.0(81)-31", "869.0-31", "sinais"),
        ("869.0(81)-34", "869.0(81).09", "sinais"),
        ("820(73)-34", "820-34", "sinais"),
        ("820-34", "820.09", "sinais"),
        ("34 S586d 2.ed. v.1", "34 S586d 2.ed. v.2", "volume"),
        ("34 S586d 2.ed. v.2", "34 S586d 2.ed. v.2 ex.2", "exemplar"),
    ],
    # Nível 3: Sinais raros (::, [], =, (=...), *, A/Z, ', auxiliares isolados, 869.0 vs 869.1, empates)
    3: [
        ("=112.2", "004", "sinais"),
        ("(0.035.2)", "(430)", "sinais"),
        ("(430)", "(=1.410)", "sinais"),
        ("(=1.410)", '"18"', "sinais"),
        ("37:321", "37::007", "sinais"),
        ("622::669", "622[669]", "sinais"),
        ("622(430)", "622(=1.366)", "sinais"),
        ('622"18"', "622*F", "sinais"),
        ("622*F", "622GOE", "sinais"),
        ("622GOE", "622-057.2", "sinais"),
        ("622-057.2", "622-78", "decimal"),
        ("622.03", "622'1", "sinais"),
        ("622'1", "622.3", "sinais"),
        ("869.0.09", "869.1", "sinais"),
        ("37(=82)", "37MARX", "sinais"),
        ("37.015.3", "378", "sinais"),
        ("002LIGHT", "002.6", "sinais"),
        ("869.0(81)-31 A848m", "869.0(81)-31 A848m", "empate"),
    ],
}

_CART_SETS_BY_LEVEL: Dict[int, List[List[str]]] = {
    1: [
        ["62", "004", "616.89", "16", "159.9"],
        ["82-93 A48", "82-93 A474f", "82-93 B12", "82-93 A474", "82-93 A5a"],
        ["869.0(81)-31 R175v 106.ed.", "869.0(81)-31 R175v 84.ed.", "869.0(81)-31 R175v", "869.0(81)-31 R175v 89.ed.", "869.0(81)-31 R175v 130.ed."],
        ["34 S586d 10.ed.", "34 S586d 2.ed. v.2", "34 S586d", "34 S586d 2.ed. v.1", "34 S586d 2.ed. v.2 ex.2"],
    ],
    2: [
        ["37-053.2", "37(81)", "37", "37(091)", "37.01", "378"],
        ["002:63", "002", "002+02", "002(81)", "002/005", "002.6"],
        ["869.0-31", "869.0(81)-34", "869.0(81)", "869.0(81)-1", "869.0(81).09", "869.0.09"],
        ["820.09", "820-34", "820(73)-34", "869.0(81)-31 A848m", "869.0(81)-31 A848d"],
    ],
    3: [
        ["622.3", "622'1", "622.03", "622-78", "622-057.2", "622GOE"],
        ["622+669", "622", "=112.2", "(430)", "622/669", "622:669"],
        ["37MARX", "37::007", "37(816.4)", "37(=82)", "37:321", "37(81)"],
        ["025.3 B582b /R", "869.0.09", "869.1", "869.0(81)-31", "025.3 B582b", "004 S586a CE"],
    ],
}

_SHELF_AUDIT_SETS_BY_LEVEL: Dict[int, List[tuple[List[str], int]]] = {
    # (lista ordenada base, quantidade de livros a deslocar)
    1: [
        (["004", "1", "159.9", "16", "616.89", "62", "7"], 1),
        (["82-93 A474", "82-93 A474f", "82-93 A48", "82-93 A5a", "82-93 B12", "82-93 C112"], 1),
        (["869.0(81)-31 R175v", "869.0(81)-31 R175v 84.ed.", "869.0(81)-31 R175v 89.ed.", "869.0(81)-31 R175v 106.ed.", "869.0(81)-31 R175v 110.ed.", "869.0(81)-31 R175v 130.ed."], 1),
    ],
    2: [
        (["37", "37:321", "37(091)", "37(81)", "37(816.4)", "37-053.2", "37.01"], 1),
        (["002+02", "002/005", "002", "002:63", "002=690", "002(81)", "002.6"], 2),
        (["869.0", "869.0(81)", "869.0(81)-1", "869.0(81)-31", "869.0(81)-34", "869.0(81).09", "869.0-31"], 1),
    ],
    3: [
        (["622+669", "622", "622:669", "622=112.2", "622(430)", "622*F", "622-057.2", "622.03"], 2),
        (["37:321", "37::007", "37(091)", "37(81)", "37(=82)", "37MARX", "37-053.2", "37.015.3"], 2),
        (["869.0(81)-31", "869.0(81)-34", "869.0(81).09", "869.0-31", "869.0.09", "869.1"], 2),
    ],
}


def generate_exercise(
    mode: str = "which_first",
    level: int = 1,
    seed: Optional[int] = None,
) -> Dict:
    """Gera um exercício interativo ('which_first', 'sort_cart' ou 'find_misplaced') no nível 1, 2 ou 3."""
    lvl = max(1, min(3, int(level)))
    rng = random.Random(seed)

    if mode == "which_first":
        pool = _PAIRS_BY_LEVEL[lvl]
        a_raw, b_raw, _ = rng.choice(pool)
        if rng.random() < 0.5:
            a_raw, b_raw = b_raw, a_raw
        pa = parse_call_number(a_raw)
        pb = parse_call_number(b_raw)
        cmp_res = compare_call_numbers(pa, pb)
        expected = "tie" if cmp_res.order == 0 else ("a" if cmp_res.order < 0 else "b")
        return {
            "mode": "which_first",
            "level": lvl,
            "prompt": "Qual destes dois livros vem ANTES (à esquerda) na estante?",
            "a": pa.to_dict(),
            "b": pb.to_dict(),
            "expected": expected,
            "rule": cmp_res.rule,
            "rule_label": RULE_LABELS.get(cmp_res.rule, cmp_res.rule),
            "comparison": cmp_res.to_dict(),
        }

    if mode == "sort_cart":
        base = list(rng.choice(_CART_SETS_BY_LEVEL[lvl]))
        expected_parsed = sort_call_numbers(base)
        expected_raws = [p.raw for p in expected_parsed]
        shuffled = list(base)
        for _ in range(10):
            rng.shuffle(shuffled)
            if shuffled != expected_raws:
                break
        return {
            "mode": "sort_cart",
            "level": lvl,
            "prompt": "Coloque os livros deste carrinho na ordem correta da estante (do 1º ao último).",
            "items": [parse_call_number(x).to_dict() for x in shuffled],
            "expected_order": [p.to_dict() for p in expected_parsed],
        }

    if mode == "find_misplaced":
        ordered_base, num_moves = rng.choice(_SHELF_AUDIT_SETS_BY_LEVEL[lvl])
        shelf = list(ordered_base)
        # Move exatamente `num_moves` itens para posições erradas garantidas pelo LNDS
        for _attempt in range(30):
            cand = list(ordered_base)
            chosen_vals = rng.sample(ordered_base, num_moves)
            for val in chosen_vals:
                old_i = cand.index(val)
                cand.pop(old_i)
                # Insere a pelo menos 2 posições de distância para criar deslocamento claro
                possible = [p for p in range(len(cand) + 1) if abs(p - old_i) >= 2]
                if not possible:
                    possible = [p for p in range(len(cand) + 1) if p != old_i]
                new_i = rng.choice(possible)
                cand.insert(new_i, val)
            audit = audit_shelf(cand)
            if len(audit.moved_indices) == num_moves:
                shelf = cand
                break
        audit = audit_shelf(shelf)
        return {
            "mode": "find_misplaced",
            "level": lvl,
            "prompt": (
                f"Leia esta prateleira da esquerda para a direita e marque o menor conjunto de livros fora do lugar "
                f"({len(audit.moved_indices)} {'livro' if len(audit.moved_indices) == 1 else 'livros'})."
            ),
            "shelf": audit.to_dict(),
        }

    raise ValueError(f"Modo de exercício desconhecido: {mode}")
