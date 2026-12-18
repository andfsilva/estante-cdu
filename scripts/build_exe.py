"""Empacota a Estante CDU (BU/UFSC) como executável Windows (.exe) e arquivo ZIP distribuível.

Uso:
    python scripts/build_exe.py
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST_DIR = os.path.join(ROOT, "dist")
BUILD_DIR = os.path.join(ROOT, "build_pyinstaller")
PACKAGE_DIR = os.path.join(DIST_DIR, "Estante-CDU-BU-UFSC")
ZIP_PATH = os.path.join(DIST_DIR, "Estante-CDU-BU-UFSC-Windows.zip")
ICON_PATH = os.path.join(ROOT, "estante_cdu", "web", "static", "img", "bu-ufsc-icon.ico")
SVG_PATH = os.path.join(ROOT, "estante_cdu", "web", "static", "img", "bu-ufsc-symbol.svg")


def generate_ico_from_svg() -> str:
    """Gera um ícone .ico nítido com múltiplos tamanhos a partir do símbolo oficial BU/UFSC."""
    if os.path.exists(ICON_PATH):
        return ICON_PATH

    import fitz
    from PIL import Image

    with open(SVG_PATH, "rb") as f:
        svg_bytes = f.read()

    doc = fitz.open(stream=svg_bytes, filetype="svg")
    page = doc[0]
    # Renderiza em alta resolução (512x512) com fundo transparente e margem de área de proteção
    scale = 440.0 / max(page.rect.width, page.rect.height)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=True)
    symbol_img = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGBA")

    # Fundo branco arredondado/limpo (conforme seção 4.3.1 do Manual BU/UFSC)
    canvas = Image.new("RGBA", (512, 512), (255, 255, 255, 255))
    ox = (512 - symbol_img.width) // 2
    oy = (512 - symbol_img.height) // 2
    canvas.paste(symbol_img, (ox, oy), symbol_img)

    canvas.save(
        ICON_PATH,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"Ícone oficial gerado: {ICON_PATH}")
    return ICON_PATH


def write_readme_txt(dest_dir: str) -> None:
    text = """============================================================
  ESTANTE CDU — Biblioteca Universitária da UFSC (BU/UFSC)
============================================================

COMO USAR (NÃO PRECISA INSTALAR PYTHON NEM INTERNET):

1. Extraia TODA esta pasta do arquivo .zip antes de abrir
   (não execute de dentro do .zip sem descompactar).
2. Mantenha a pasta "data" (com o arquivo acervo_index.tsv)
   junto do arquivo "Estante CDU.exe".
3. Dê clique duplo em "Estante CDU.exe".
   - Na primeira execução, o Windows Defender / SmartScreen
     pode exibir o aviso "O Windows protegeu o computador"
     por ser um programa sem certificado digital pago.
     Clique em "Mais informações" e depois em
     "Executar assim mesmo".
4. O navegador abrirá automaticamente no endereço local
   (ex.: http://127.0.0.1:5000).
5. Mantenha a janela preta aberta enquanto usar a ferramenta.
   Para encerrar, basta fechar a janela preta.

O QUE FUNCIONA OFFLINE (SEM INTERNET E SEM IA):
- Ordenação puramente por regras da CDU (qualquer notação)
- Comparador de etiquetas e escada de sinais
- Busca de mais de 208 mil livros reais da BU/UFSC
- "Onde este livro entra?" no catálogo da BU/UFSC
- Guardar o carrinho e Conferir a estante (menor nº de movimentos)
- Todas as 7 lições, exercícios em 3 níveis e referências ABNT

CONSULTA AO VIVO NO PERGAMUM (OPCIONAL, COM INTERNET):
- Na aba "Número de Acervo", marque a opção de consulta ao vivo
  para ver situação de empréstimo e acervos novos diretamente na
  API pública do Pergamum UFSC.
"""
    with open(os.path.join(dest_dir, "LEIA-ME.txt"), "w", encoding="utf-8") as f:
        f.write(text)


def main() -> int:
    icon_file = generate_ico_from_svg()

    static_src = os.path.join(ROOT, "estante_cdu", "web", "static")
    entry_script = os.path.join(ROOT, "run.py")
    os.makedirs(DIST_DIR, exist_ok=True)
    os.makedirs(BUILD_DIR, exist_ok=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        "Estante CDU",
        "--icon",
        icon_file,
        "--distpath",
        DIST_DIR,
        "--workpath",
        BUILD_DIR,
        "--specpath",
        BUILD_DIR,
        "--add-data",
        f"{static_src};estante_cdu/web/static",
        entry_script,
    ]
    print("Executando PyInstaller...")
    proc = subprocess.run(cmd, cwd=ROOT)
    if proc.returncode != 0:
        print("Erro no PyInstaller!", file=sys.stderr)
        return proc.returncode

    exe_built = os.path.join(DIST_DIR, "Estante CDU.exe")
    if not os.path.exists(exe_built):
        print(f"Executável não encontrado em {exe_built}", file=sys.stderr)
        return 1

    # Monta pasta distribuível limpa
    if os.path.exists(PACKAGE_DIR):
        shutil.rmtree(PACKAGE_DIR)
    os.makedirs(os.path.join(PACKAGE_DIR, "data"), exist_ok=True)

    shutil.copy2(exe_built, os.path.join(PACKAGE_DIR, "Estante CDU.exe"))
    tsv_src = os.path.join(ROOT, "data", "acervo_index.tsv")
    if os.path.exists(tsv_src):
        shutil.copy2(tsv_src, os.path.join(PACKAGE_DIR, "data", "acervo_index.tsv"))
    write_readme_txt(PACKAGE_DIR)

    # Compacta em ZIP pronto para envio
    if os.path.exists(ZIP_PATH):
        os.remove(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for folder_root, _, files in os.walk(PACKAGE_DIR):
            for fname in files:
                full = os.path.join(folder_root, fname)
                rel = os.path.relpath(full, DIST_DIR)
                zf.write(full, rel)

    # Limpa temporários de build
    shutil.rmtree(BUILD_DIR, ignore_errors=True)

    exe_mb = os.path.getsize(exe_built) / (1024 * 1024)
    zip_mb = os.path.getsize(ZIP_PATH) / (1024 * 1024)
    print(f"\nPronto!")
    print(f"  Executável: {os.path.join(PACKAGE_DIR, 'Estante CDU.exe')} ({exe_mb:.1f} MB)")
    print(f"  ZIP pronto: {ZIP_PATH} ({zip_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
