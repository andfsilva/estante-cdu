# Estante CDU — Biblioteca Universitária da UFSC (BU/UFSC)

Ferramenta web e biblioteca Python pura para **ordenar livros na estante pela Classificação Decimal Universal (CDU)** usando regras puras (independentes de lista prévia e **100% independente de IA**) e **ensinar iniciantes** a ler etiquetas, organizar carrinhos e conferir prateleiras no contexto da **BU/UFSC (sistema Pergamum)**.

Interface desenvolvida segundo o **Manual de Identidade Visual da Biblioteca Universitária da UFSC** (jul. 2020 — cores oficiais `#007ac3` e `#ffd400`, tipografia institucional **Cabin**, símbolo gráfico oficial e área de proteção sobre fundo claro).

## Baixar pronto para usar (Releases)

Para colegas e estagiários que não querem lidar com código ou terminal, baixe o pacote pronto na aba **Releases**:
- **Windows (`Estante-CDU-BU-UFSC-Windows.zip`):** descompacte toda a pasta e dê clique duplo em `Estante CDU.exe` (não precisa instalar Python; já inclui o índice offline de 208.325 livros da BU/UFSC).
- **Linux / macOS (`Estante-CDU-BU-UFSC-Linux.tar.gz`):** extraia e rode `./iniciar-estante-cdu.sh` (usa apenas o Python 3 do sistema — sem Flask, sem `pip`, sem `sudo`; já inclui o índice offline).

## Funcionalidades

1. **Ordenação puramente por regras (núcleo sem interface em `estante_cdu/core/`):**
   - Tokenizador recursivo da CDU seguindo a escada completa da BSI PD 1000:2003 (`+` < `/` < FIM < `:` < `::` < `[ ]` < `=` < `(0…)` < `(1/9)` < `(=…)` < `"…"` < `*` < `A/Z` < `-` < `.0` < `'` < algarismo seguinte).
   - Leitura decimal dos números principais e dos números de autor (Cutter-Sanborn / PHA), desempate por marca da obra, edição numérica (sem indicação = 1ª), tomo, volume e exemplar, e separação de estantes por marca de coleção (`/R`, `CE`, `IBGE`, etc.).
   - Chave textual de ordenação (`sort_key`) matematicamente equivalente ao comparador, verificada sem inversões nos **208.325 livros CDU** reais da BU/UFSC.
   - Notações malformadas são preservadas e sinalizadas com aviso em vez de ocultadas.
2. **Modo Só Classificação + "Onde este livro entra?":**
   - Ordena qualquer lista de números de chamada (só CDU, etiqueta completa, formato MARC `$b/$c`, `/R`, espaços na CDU), mostra lombadas coloridas por faceta, guias de classe e explica cada par de vizinhos destacando o ponto exato de separação.
   - Localiza qualquer etiqueta (mesmo inédita) entre os livros reais da BU/UFSC com explicação em relação aos dois vizinhos.
3. **Modo Número de Acervo (Carrinho + Conferir Estante):**
   - Compatível com leitor de código de barras USB/Bluetooth (`Enter` ao final).
   - **Guardar o carrinho:** agrupa por seção/coleção, ordena com explicações e marca livros já guardados (`localStorage`).
   - **Conferir a estante:** calcula o **menor conjunto de livros a mover** (complemento da maior subsequência não decrescente — LNDS) e mostra entre quais vizinhos cada livro entra.
   - Índice offline gerado do ISO 2709 (`data/acervo_index.tsv`) + proxy backend sem CORS para a API pública do Pergamum (`/api/acervo/{acervo}/exemplary-data`).
   - Arquitetura preparada para leitura futura de código de barras de exemplar (`PergamumAuthenticatedBarcodeProvider` para `/v1/acervo/consultaExemplar`).
4. **Aprender & Praticar:**
   - 7 lições curtas com exemplos reais da BU/UFSC (*Vidas secas*, Machado de Assis, escada da classe `37`, boas práticas de manuseio e conservação).
   - Comparador interativo com escada de sinais visual.
   - Exercícios em 3 níveis (*Qual vem antes?*, *Guardar um carrinho*, *Achar o livro fora do lugar*) com estatísticas de acertos por tipo de regra.
5. **Referências (ABNT) e Convenções:**
   - Seção completa em ABNT explicando o que cada fonte sustenta, indicações para aprofundamento e lista separada das convenções da ferramenta sem fonte publicada.
6. **Userscript opcional (`userscript/estante-cdu-pergamum.user.js`):**
   - Para consultas diretamente na origem `pergamum.ufsc.br` via Tampermonkey.

## Como executar a partir do código-fonte

Funciona com **zero dependências externas** (usa Flask se estiver instalado, ou automaticamente o servidor HTTP nativo do Python 3):

```bash
# 1. (Opcional) Gerar o índice offline a partir dos dados abertos da BU/UFSC
python3 scripts/build_index.py --marc /caminho/para/all-edited-records.mrc.tar.xz

# 2. Iniciar a aplicação e abrir o navegador
python3 run.py --open
```

## Gerar pacotes distribuíveis (Windows e Linux)

```bash
# Pacote universal Linux (.tar.gz e .zip — zero dependências)
python3 scripts/build_linux_bundle.py

# Executável Windows (.exe e .zip — requer Flask + PyInstaller)
python scripts/build_exe.py
```

## Testes automatizados

```bash
python3 -m unittest discover -s tests -v
```
