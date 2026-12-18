"""Empacota a versão universal Linux (zero dependências externas) em .tar.gz e .zip.

Por que este formato é ideal para Linux:
- Usa APENAS a biblioteca padrão do Python 3 (já presente em Ubuntu, Debian,
  Linux Mint, Fedora, Arch e também no macOS) — sem `pip install`, sem Flask,
  sem internet e sem incompatibilidade de versão da glibc entre distros!
- Preserva quebras de linha Unix (LF) e permissões executáveis (`chmod +x`)
  tanto no `.tar.gz` quanto no `.zip`.
- Inclui instalador opcional de atalho no menu de aplicativos (`.desktop`) com
  o símbolo oficial vetorial da BU/UFSC e script opcional para gerar binário
  ELF via PyInstaller diretamente no Linux, se desejado.

Uso:
    python scripts/build_linux_bundle.py
"""

from __future__ import annotations

import io
import os
import shutil
import stat
import tarfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST_DIR = os.path.join(ROOT, "dist")
BUNDLE_NAME = "Estante-CDU-BU-UFSC-Linux"
STAGE_DIR = os.path.join(DIST_DIR, BUNDLE_NAME)
TAR_GZ_PATH = os.path.join(DIST_DIR, f"{BUNDLE_NAME}.tar.gz")
ZIP_PATH = os.path.join(DIST_DIR, f"{BUNDLE_NAME}.zip")


INICIAR_SH = """#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Erro: python3 não encontrado. Instale com: sudo apt install python3" >&2
  exit 1
fi

exec python3 "$DIR/run.py" --stdlib --open "$@"
"""

INSTALAR_ATALHO_SH = """#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS_DIR"

DESKTOP_FILE="$APPS_DIR/estante-cdu-bu-ufsc.desktop"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Estante CDU (BU/UFSC)
Comment=Ordenação por regras da CDU e ensino prático · Biblioteca Universitária da UFSC
Exec="$DIR/iniciar-estante-cdu.sh"
Icon=$DIR/estante_cdu/web/static/img/bu-ufsc-symbol.svg
Terminal=true
Categories=Education;Office;
StartupNotify=true
EOF

chmod +x "$DESKTOP_FILE"
echo "Atalho instalado no menu de aplicativos: $DESKTOP_FILE"
"""

BUILD_LINUX_BIN_SH = """#!/usr/bin/env bash
# Opcional: execute este script EM UMA MÁQUINA LINUX se quiser gerar um binário ELF único via PyInstaller.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"

python3 -m venv .venv_build
source .venv_build/bin/activate
pip install --quiet pyinstaller
pyinstaller --noconfirm --clean --onefile \\
  --name "estante-cdu" \\
  --add-data "estante_cdu/web/static:estante_cdu/web/static" \\
  run.py

echo "Binário Linux gerado em: $DIR/dist/estante-cdu"
echo "Mantenha a pasta data/acervo_index.tsv ao lado do binário."
"""

LEIA_ME_LINUX = """============================================================
  ESTANTE CDU — Biblioteca Universitária da UFSC (BU/UFSC)
  Versão Universal para Linux (e macOS) · Zero dependências
============================================================

REQUISITO:
- Apenas Python 3 (já vem instalado por padrão no Ubuntu,
  Debian, Linux Mint, Fedora, Arch e macOS).
- NÃO precisa instalar Flask, NÃO precisa de pip, NÃO precisa
  de sudo/administrador, NÃO precisa de internet e NÃO usa IA.

COMO USAR:

1. Extraia o arquivo:
      tar -xzf Estante-CDU-BU-UFSC-Linux.tar.gz
      cd Estante-CDU-BU-UFSC-Linux
   (ou extraia o .zip pelo gerenciador de arquivos)

2. Execute:
      ./iniciar-estante-cdu.sh

   O servidor local inicia automaticamente usando os 208.325
   livros reais da BU/UFSC (em data/acervo_index.tsv) e abre
   o navegador em http://127.0.0.1:5000 (ou na próxima porta
   livre). Para encerrar, pressione Ctrl+C no terminal.

3. (Opcional) Criar atalho com ícone da BU/UFSC no menu de
   aplicativos do Linux:
      ./instalar-atalho-desktop.sh

4. (Opcional) Se quiser compartilhar na rede local da biblioteca:
      ./iniciar-estante-cdu.sh --host 0.0.0.0 --port 5000

5. (Opcional) Se quiser compilar um binário ELF único no próprio
   Linux (via PyInstaller):
      ./scripts/build_linux_bin.sh
"""


def _write_lf(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content.replace("\r\n", "\n"))


def _copy_project_tree(stage_dir: str) -> None:
    if os.path.exists(stage_dir):
        shutil.rmtree(stage_dir)
    os.makedirs(stage_dir, exist_ok=True)

    # Copia pacote estante_cdu (sem __pycache__ e sem .pyc)
    def ignore_junk(_src, names):
        return [n for n in names if n == "__pycache__" or n.endswith((".pyc", ".pyo", ".ico"))]

    shutil.copytree(
        os.path.join(ROOT, "estante_cdu"),
        os.path.join(stage_dir, "estante_cdu"),
        ignore=ignore_junk,
    )
    # Copia run.py garantindo LF
    with open(os.path.join(ROOT, "run.py"), "r", encoding="utf-8") as f:
        _write_lf(os.path.join(stage_dir, "run.py"), f.read())

    # Copia índice offline de 208 mil livros
    tsv_src = os.path.join(ROOT, "data", "acervo_index.tsv")
    if os.path.exists(tsv_src):
        os.makedirs(os.path.join(stage_dir, "data"), exist_ok=True)
        shutil.copy2(tsv_src, os.path.join(stage_dir, "data", "acervo_index.tsv"))

    # Scripts e documentação Linux com quebras de linha Unix (LF)
    _write_lf(os.path.join(stage_dir, "iniciar-estante-cdu.sh"), INICIAR_SH)
    _write_lf(os.path.join(stage_dir, "instalar-atalho-desktop.sh"), INSTALAR_ATALHO_SH)
    _write_lf(os.path.join(stage_dir, "scripts", "build_linux_bin.sh"), BUILD_LINUX_BIN_SH)
    _write_lf(os.path.join(stage_dir, "LEIA-ME-LINUX.txt"), LEIA_ME_LINUX)


def _is_executable_rel(rel_posix: str) -> bool:
    return rel_posix.endswith(".sh") or rel_posix.endswith("/run.py")


def build_tar_gz(stage_dir: str, out_path: str) -> None:
    if os.path.exists(out_path):
        os.remove(out_path)
    with tarfile.open(out_path, "w:gz", compresslevel=6) as tf:
        for folder_root, _, files in os.walk(stage_dir):
            for fname in sorted(files):
                full = os.path.join(folder_root, fname)
                rel = os.path.relpath(full, DIST_DIR).replace("\\", "/")
                ti = tf.gettarinfo(full, arcname=rel)
                ti.uid = 0
                ti.gid = 0
                ti.uname = "root"
                ti.gname = "root"
                ti.mode = 0o755 if _is_executable_rel(rel) else 0o644
                with open(full, "rb") as f:
                    tf.addfile(ti, f)


def build_zip_unix(stage_dir: str, out_path: str) -> None:
    if os.path.exists(out_path):
        os.remove(out_path)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for folder_root, _, files in os.walk(stage_dir):
            for fname in sorted(files):
                full = os.path.join(folder_root, fname)
                rel = os.path.relpath(full, DIST_DIR).replace("\\", "/")
                st = os.stat(full)
                zi = zipfile.ZipInfo(rel, date_time=time.localtime(st.st_mtime)[:6])
                zi.compress_type = zipfile.ZIP_DEFLATED
                # Marca sistema Unix (3) + permissão executável 0755 para scripts .sh
                zi.create_system = 3
                unix_mode = (stat.S_IFREG | (0o755 if _is_executable_rel(rel) else 0o644))
                zi.external_attr = unix_mode << 16
                with open(full, "rb") as f:
                    zf.writestr(zi, f.read())


def main() -> int:
    os.makedirs(DIST_DIR, exist_ok=True)
    _copy_project_tree(STAGE_DIR)
    build_tar_gz(STAGE_DIR, TAR_GZ_PATH)
    build_zip_unix(STAGE_DIR, ZIP_PATH)

    tar_mb = os.path.getsize(TAR_GZ_PATH) / (1024 * 1024)
    zip_mb = os.path.getsize(ZIP_PATH) / (1024 * 1024)
    print(f"Pacote Linux (.tar.gz): {TAR_GZ_PATH} ({tar_mb:.1f} MB)")
    print(f"Pacote Linux (.zip):    {ZIP_PATH} ({zip_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
