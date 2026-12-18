# Estante CDU — Biblioteca Universitária da UFSC (BU/UFSC)

> **Status: Em fase de testes.** Este repositório ainda está em validação e pode passar por ajustes de regras, interface e documentação conforme o uso prático em biblioteca.

Ferramenta local (web + biblioteca Python pura) para **ordenar livros na estante pela Classificação Decimal Universal (CDU)** usando regras puras e **ensinar iniciantes** a ler etiquetas, organizar carrinhos e conferir prateleiras no contexto da **BU/UFSC (sistema Pergamum)**.

- **Desenvolvido com Google Antigravity (modelo Gemini 4):** o projeto foi criado com apoio do Google Antigravity, mas **em execução a ferramenta é 100% independente de IA** — todo o motor de ordenação, explicação, conferência de estante e exercícios é código determinístico local (sem modelos de linguagem, sem chaves de API e sem custo).
- **Zero dependências obrigatórias:** roda usando **apenas a biblioteca padrão do Python 3** (Flask é totalmente opcional).
- **Identidade visual oficial:** segue o [Manual de Identidade Visual da Biblioteca Universitária da UFSC (jul. 2020)](https://repositorio.ufsc.br/handle/123456789/217556) (cores `#007ac3` e `#ffd400`, tipografia institucional **Cabin** e símbolo gráfico oficial sobre fundo claro).

---

## Sumário
1. [Telas do sistema](#telas-do-sistema)
2. [Requisitos e versões de Python](#requisitos-e-versões-de-python)
3. [Como instalar o Python 3](#como-instalar-o-python-3)
4. [Como baixar o projeto](#como-baixar-o-projeto)
5. [Como rodar (Windows, Linux e macOS)](#como-rodar-windows-linux-e-macos)
6. [Opcional: gerar o índice offline dos ~208 mil livros da BU/UFSC](#opcional-gerar-o-índice-offline-dos-208-mil-livros-da-buufsc)
7. [Opcional: instalar o Flask](#opcional-instalar-o-flask)
8. [O que funciona com e sem o índice offline](#o-que-funciona-com-e-sem-o-índice-offline)
9. [Compartilhar na rede local da biblioteca](#compartilhar-na-rede-local-da-biblioteca)
10. [Userscript para uso direto no Pergamum](#userscript-para-uso-direto-no-pergamum)
11. [Funcionalidades e regras aplicadas](#funcionalidades-e-regras-aplicadas)
12. [Estrutura do projeto](#estrutura-do-projeto)
13. [Testes automatizados](#testes-automatizados)
14. [Solução de problemas comuns](#solução-de-problemas-comuns)
15. [Desenvolvimento, créditos e direitos autorais](#desenvolvimento-créditos-e-direitos-autorais)

---

## Telas do sistema

### 1. Modo Só Classificação + "Onde este livro entra?"
Ordena qualquer lista de números de chamada por regras puras e localiza qualquer etiqueta (mesmo inédita, como *Vidas secas 95.ed.*) entre os 208.325 livros reais da BU/UFSC, explicando a posição frente aos dois vizinhos.

![Modo Só Classificação e painel Onde este livro entra?](docs/screenshots/01-so-classificacao-onde-entra.png)

### 2. Estante visual com lombadas coloridas por faceta CDU
Legenda de cores por faceta (número principal, lugar, forma, tempo, hífen, ponto-zero, autor, edição, coleção), guias divisórias com o nome da classe e conectores interativos entre vizinhos.

![Estante visual ordenada com lombadas coloridas por faceta CDU](docs/screenshots/02-estante-facetas-cdu.png)

### 3. Modo Número de Acervo — Guardar o carrinho
Agrupa os livros por seção/coleção (*Acervo Geral*, *Coleção Especial CE*, *Referência /R*), ordena cada seção com motivo entre vizinhos e permite marcar cada volume guardado com barra de progresso.

![Modo Guardar o carrinho agrupado por seções com marcação de guardado](docs/screenshots/03-guardar-carrinho.png)

### 4. Modo Número de Acervo — Conferir a estante (LNDS)
Lê a prateleira da esquerda para a direita e aponta o **menor conjunto possível de livros a mover** (complemento da maior subsequência não decrescente), destacando entre quais vizinhos cada livro entra e o ponto exato de desempate.

![Conferência de estante apontando o menor conjunto de livros fora do lugar](docs/screenshots/04-conferir-estante-lnds.png)

### 5. Comparador de etiquetas e Escada de arquivamento da CDU
Mostra o veredicto, o trecho decisivo destacado em amarelo nas duas etiquetas e ilumina os degraus envolvidos na escada de sinais da CDU.

![Comparador de etiquetas com destaque do ponto de separação e escada de sinais](docs/screenshots/05-comparador-escada.png)

### 6. Aprender & Praticar (lições, exercícios e desempenho por regra)
Sete módulos curtos com exemplos reais da BU/UFSC (como *Vidas secas*, Machado de Assis e a classe `37`), exercícios em 3 níveis e painel de estatísticas de acertos por tipo de regra.

![Módulo Aprender e Praticar dissecando a etiqueta real de Vidas secas](docs/screenshots/06-aprender-licao-vidas-secas.png)

---

## Requisitos e versões de Python

| Componente | Requisito | Observação |
|---|---|---|
| **Python** | **3.8 ou superior** (recomendado **3.10 – 3.13**) | Testado em **Python 3.12.5**; compatível com Python 3.8, 3.9, 3.10, 3.11, 3.12 e 3.13+. |
| **Sistema operacional** | Windows 10/11, Linux (Ubuntu, Debian, Mint, Fedora, Arch…) ou macOS | Mesma base de código em todos os sistemas. |
| **Pacotes externos (`pip`)** | **Nenhum obrigatório** | Quando o Flask não está instalado, o programa usa automaticamente o servidor HTTP nativo do Python (`http.server.ThreadingHTTPServer`). |
| **Flask** *(opcional)* | `Flask >= 3.0, < 4.0` | Opcional; usado automaticamente se estiver instalado. |
| **Navegador** | Chrome, Edge, Firefox ou Safari | Responsivo (desktop e celular) e navegável por teclado. |
| **Leitor de código de barras** *(opcional)* | Qualquer leitor USB/Bluetooth em modo teclado | Funciona enviando `Enter` após o número de acervo. |
| **Espaço em disco** | ~1 MB (só o código) / ~110 MB (com `.mrc.tar.xz` + índice TSV offline) | O índice offline é opcional. |

Para conferir se você já tem Python 3 instalado e qual é a versão:

- **Windows (PowerShell ou Prompt de Comando):**
  ```powershell
  python --version
  ```
  *(se não funcionar, tente `py --version`)*
- **Linux / macOS (Terminal):**
  ```bash
  python3 --version
  ```

---

## Como instalar o Python 3

### Windows 10 / 11
1. Acesse https://www.python.org/downloads/ e baixe a versão mais recente do **Python 3** (ex.: 3.12 ou 3.13).
2. Abra o instalador e **marque a caixinha** **`Add python.exe to PATH`** na parte inferior da primeira tela (passo importante!).
3. Clique em **Install Now** e aguarde finalizar.
4. Feche e abra novamente o Prompt de Comando / PowerShell e confira com `python --version`.

### Linux (Ubuntu, Debian, Linux Mint)
O Python 3 normalmente já vem instalado. Se precisar instalar ou atualizar:
```bash
sudo apt update
sudo apt install -y python3
```

### Linux (Fedora)
```bash
sudo dnf install -y python3
```

### Linux (Arch / Manjaro)
```bash
sudo pacman -S python
```

### macOS
Instale pelo instalador oficial em https://www.python.org/downloads/macos/ ou via Homebrew:
```bash
brew install python
```

---

## Como baixar o projeto

Você pode escolher qualquer uma das duas formas abaixo:

### Opção A — Sem usar Git (mais simples)
1. Abra https://github.com/andfsilva/estante-cdu.
2. Clique no botão verde **`<> Code`** → **`Download ZIP`**.
3. **Extraia (descompacte)** a pasta do arquivo `.zip` em um local de sua preferência (ex.: `Documentos\estante-cdu`).

### Opção B — Usando Git
```bash
git clone https://github.com/andfsilva/estante-cdu.git
cd estante-cdu
```

---

## Como rodar (Windows, Linux e macOS)

> Não é necessário executar `pip install` para começar.

### No Windows
- **Jeito mais fácil:** abra a pasta extraída no Explorador de Arquivos e dê **clique duplo em `Iniciar Estante CDU.bat`**.
- **Ou pelo PowerShell / Prompt de Comando:**
  ```powershell
  cd caminho\para\estante-cdu
  python run.py --open
  ```

### No Linux ou macOS
```bash
cd /caminho/para/estante-cdu
python3 run.py --open
```

O servidor iniciará localmente (porta padrão `5000`, buscando automaticamente a próxima porta livre se a `5000` estiver ocupada) e abrirá o endereço `http://127.0.0.1:5000` no navegador.

**Mantenha a janela do terminal aberta enquanto estiver usando a ferramenta.** Para encerrar, feche a janela ou pressione `Ctrl+C`.

### Opções úteis da linha de comando (`run.py`)
```bash
python3 run.py --help            # Lista todas as opções
python3 run.py --port 8080       # Escolhe uma porta preferencial
python3 run.py --no-open         # Inicia sem abrir o navegador automaticamente
python3 run.py --stdlib          # Força o servidor HTTP nativo do Python (mesmo com Flask instalado)
python3 run.py --host 0.0.0.0    # Libera acesso na rede local (ver seção abaixo)
```

---

## Opcional: gerar o índice offline dos ~208 mil livros da BU/UFSC

O repositório Git mantém apenas o código-fonte (sem o arquivo de 27 MB do catálogo). Você pode gerar o índice local `data/acervo_index.tsv` a qualquer momento diretamente dos **Dados Abertos da Catalogação da BU/UFSC** (`all-edited-records.mrc.tar.xz`, ~79 MB):

### Em 1 comando (baixa automaticamente e indexa em fluxo)
- **Windows:**
  ```powershell
  python scripts/build_index.py --download
  ```
- **Linux / macOS:**
  ```bash
  python3 scripts/build_index.py --download
  ```

### Se você já baixou o arquivo `.mrc.tar.xz` manualmente
Fonte oficial: https://decti.bu.ufsc.br/catalogacao/dados-abertos/

```bash
python3 scripts/build_index.py --marc /caminho/para/all-edited-records.mrc.tar.xz
```

O script lê todos os ~290 mil registros ISO 2709 em fluxo (sem estourar memória), filtra os ~208 mil livros com classificação CDU, verifica **zero inversões entre vizinhos** e grava `data/acervo_index.tsv`. Da próxima vez que rodar `run.py`, o catálogo offline será carregado automaticamente.

---

## Opcional: instalar o Flask

A ferramenta **não exige Flask** para funcionar. Caso prefira usar Flask (por exemplo, para desenvolvimento web ou rodar os testes específicos do adaptador Flask):

### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py --open
```

### Linux / macOS
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 run.py --open
```

---

## O que funciona com e sem o índice offline

| Funcionalidade | Só clonando o repositório (sem índice TSV) | Com `data/acervo_index.tsv` gerado |
|---|---|---|
| **Só Classificação** (ordenar e explicar qualquer CDU/etiqueta) | Sim (100% offline) | Sim (100% offline) |
| **Comparador** + Escada de sinais da CDU | Sim (100% offline) | Sim (100% offline) |
| **Conferir a estante (LNDS)** por números de chamada | Sim (100% offline) | Sim (100% offline) |
| **Aprender & Praticar** (7 lições, exercícios em 3 níveis e estatísticas) | Sim (100% offline) | Sim (100% offline) |
| **Referências (ABNT)** e convenções sem fonte | Sim (100% offline) | Sim (100% offline) |
| **Número de Acervo** (Carrinho e Conferir Estante) | Sim, via API pública do Pergamum *(com internet)* | Sim, instantâneo **offline** + fallback ao vivo no Pergamum |
| **"Onde este livro entra?"** (entre livros reais da BU/UFSC) | Requer o índice TSV | Sim, busca binária instantânea nos ~208 mil livros |

---

## Compartilhar na rede local da biblioteca

Para acessar de outro computador ou celular conectado no **mesmo Wi-Fi / rede local**:

```bash
python3 run.py --host 0.0.0.0 --port 5000
```

Descubra o IP local do computador onde a ferramenta está rodando (`ipconfig` no Windows ou `hostname -I` no Linux) e abra `http://<SEU-IP>:5000` nos outros aparelhos (pode ser necessário liberar a porta `5000` no firewall local).

---

## Userscript para uso direto no Pergamum

O arquivo [`userscript/estante-cdu-pergamum.user.js`](userscript/estante-cdu-pergamum.user.js) pode ser instalado no **Tampermonkey** (Chrome/Edge/Firefox) para consultar etiquetas diretamente dentro da origem `pergamum.ufsc.br` (sem CORS) e enviar a classificação para a instância local da Estante CDU.

---

## Funcionalidades e regras aplicadas

- **Ordenação puramente por regras (independente de lista):** funciona com qualquer notação CDU, inclusive combinações inéditas.
- **Ordem de elementos:**
  1. **Coleção** (Acervo Geral primeiro; marcas como `/R`, `CE`, `IBGE` separam estantes físicas).
  2. **CDU tokenizada** pela escada da BSI PD 1000:2003 (do geral para o específico):
     `+` < `/` < FIM < `:` < `::` < `[ ]` < `=` < `(0…)` < `(1/9)` < `(=…)` < `"…"` < `*` < `A/Z` < `-` < `.0` < `'` < algarismo seguinte.
     Auxiliares comuns isolados vêm antes de qualquer número; números principais são lidos como frações decimais (`616.89` < `62`); mesmo auxiliar compara o conteúdo recursivamente (`(81)` < `(816.4)`).
  3. **Notação de autor (Cutter-Sanborn / PHA):** letra em ordem alfabética; algarismos lidos como decimais (`A474` < `A48`); marca da obra vazia primeiro, depois alfabética.
  4. **Edição** numérica (convenção explícita: sem indicação = 1ª; `84.ed.` < `106.ed.`), depois **tomo**, **volume** e **exemplar**, numéricos.
  5. **Empates:** números idênticos ficam juntos (ex. real da BU/UFSC: `869.0(81)-31 A848m` para três romances de Machado de Assis).
- **Notações malformadas:** preservadas com avisos claros em vez de ocultadas.
- **Conferência de estante:** usa o complemento da **Maior Subsequência Não Decrescente (LNDS)** para indicar o menor conjunto possível de livros a mover e exatamente entre quais vizinhos cada livro entra.
- **Arquitetura preparada para código de exemplar (adiado):** a interface `PergamumAuthenticatedBarcodeProvider` em `estante_cdu/core/lookup.py` já está estruturada para futura integração com token na API REST autenticada do Pergamum (`/v1/acervo/consultaExemplar`).

---

## Estrutura do projeto

```text
estante-cdu/
├── run.py                             # Ponto de entrada universal (Flask ou Python stdlib)
├── Iniciar Estante CDU.bat            # Atalho clicável para Windows
├── requirements.txt                   # Dependência opcional (Flask)
├── scripts/
│   ├── build_index.py                 # Baixa/lê o ISO 2709 da BU/UFSC e gera data/acervo_index.tsv
│   ├── build_exe.py                   # (Opcional) Empacota executável Windows (.exe + .zip)
│   └── build_linux_bundle.py          # (Opcional) Empacota pacote distribuível Linux (.tar.gz + .zip)
├── estante_cdu/
│   ├── core/                          # Núcleo puro (100% stdlib, sem interface)
│   │   ├── models.py                  # Modelos e enumeração da escada CDU
│   │   ├── tokenizer.py               # Tokenizador recursivo + facetas + avisos
│   │   ├── parser.py                  # Parser de etiquetas (padrão, MARC, /R, espaços da API)
│   │   ├── comparator.py              # Comparador estrito + explicações + destaques
│   │   ├── sort_key.py                # Chave textual equivalente ao comparador
│   │   ├── shelf.py                   # Conferência LNDS + agrupamento do carrinho
│   │   ├── marc.py                    # Leitor ISO 2709 em fluxo (.mrc / .mrc.tar.xz)
│   │   ├── lookup.py                  # Índice TSV offline + API pública Pergamum + stub exemplar
│   │   ├── guides.py                  # Guias de estante CDU
│   │   └── pedagogy.py                # 7 lições, exercícios em 3 níveis e referências ABNT
│   └── web/
│       ├── handlers.py                # Regras das rotas JSON (independente de framework)
│       ├── stdlib_server.py           # Servidor HTTP multithread 100% stdlib
│       ├── app.py                     # Adaptador opcional Flask
│       └── static/                    # Interface HTML/CSS/JS puro + símbolo vetorial BU/UFSC
├── userscript/
│   └── estante-cdu-pergamum.user.js   # Userscript opcional para Tampermonkey
├── data/                              # Onde fica data/acervo_index.tsv quando gerado
└── tests/                             # Suíte de testes unitários e de integração
```

---

## Testes automatizados

Os testes do núcleo puro e do servidor stdlib rodam sem nenhuma dependência externa:

```bash
# Todos os testes (se Flask estiver instalado, roda todos os 28 testes)
python3 -m unittest discover -s tests -v

# Apenas os testes do núcleo puro (sem precisar de Flask)
python3 -m unittest tests.test_core_acceptance tests.test_parser_and_malformed tests.test_shelf_lnds tests.test_marc_and_lookup -v
```

---

## Solução de problemas comuns

- **`'python' não é reconhecido como um comando interno` (Windows):** reinstale o Python marcando **`Add python.exe to PATH`**, ou execute `py -3 run.py --open`.
- **`Failed to fetch` no navegador:** acontece se a janela do terminal onde `run.py` estava rodando foi fechada. Basta abrir o servidor novamente e recarregar a página (`F5`).
- **Porta 5000 já ocupada:** não é necessário configurar nada — o `run.py` escolhe automaticamente a próxima porta livre (`5001`, `5002`…) e mostra o endereço exato no terminal.
- **Consulta ao vivo no Pergamum indisponível:** o modo *Só Classificação*, *Comparador*, *Aprender & Praticar*, *Referências* e todos os livros presentes em `data/acervo_index.tsv` continuam funcionando normalmente sem acesso à internet.

---

## Desenvolvimento, créditos e direitos autorais

### Status e desenvolvimento
- **Fase de testes:** este repositório encontra-se em fase de testes e validação prática; sugestões, correções e relatos de casos reais de catalogação são bem-vindos.
- **Ferramenta de criação:** este projeto foi desenvolvido com **Google Antigravity** utilizando o modelo **Gemini 4**. Apesar de construído com auxílio de IA, **a aplicação não usa nem depende de IA para funcionar** — toda a lógica executa localmente de forma determinística.

### Fontes normativas e institucionais
Todas as referências normativas e bibliográficas em formato ABNT (BSI PD 1000:2003, USP, Cutter, Cutter-Sanborn, Tabela PHA/Prado, UFC, Santos/UFES, NPS *Conserve O Gram* 19/18, AMNH, The Met, Dados Abertos BU/UFSC, API Pergamum e Manual de Identidade Visual BU/UFSC 2020), bem como a lista separada das convenções próprias da ferramenta sem fonte publicada, estão documentadas dentro da própria aplicação na aba **Referências (ABNT)**.

### Direitos autorais e uso permitido
Você pode **copiar, usar, adaptar e redistribuir** livremente este projeto (código-fonte e materiais didáticos), **desde que dê o devido crédito**:
1. **Ao repositório original:** `Estante CDU` — https://github.com/andfsilva/estante-cdu (Anderson Florentino da Silva);
2. **À Biblioteca Universitária da Universidade Federal de Santa Catarina (BU/UFSC):** pelos dados abertos de catalogação (DECTI/BU/UFSC), pelo contexto do acervo no sistema Pergamum e pelas diretrizes do Manual de Identidade Visual da BU/UFSC (jul. 2020).

> **Observação sobre a marca da BU/UFSC:** o símbolo gráfico e a marca institucional da Biblioteca Universitária pertencem à **UFSC / BU/UFSC** e devem respeitar as regras de aplicação e usos corretos previstas no [Manual de Identidade Visual da BU/UFSC](https://repositorio.ufsc.br/handle/123456789/217556). Caso adapte esta ferramenta para outra instituição, substitua o símbolo e a assinatura institucional pelos da sua biblioteca, mantendo os créditos ao repositório original e à BU/UFSC.
