@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Iniciando Estante CDU (BU/UFSC)...
echo Nenhuma IA ou pacote externo e necessario — roda localmente com Python 3.
echo Para encerrar o servidor, feche esta janela ou pressione Ctrl+C.
echo.

where python >nul 2>nul
if %errorlevel%==0 (
    python run.py --open
    goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 run.py --open
    goto :end
)

echo [ERRO] Python 3 nao encontrado neste computador.
echo Instale o Python 3.10+ em https://www.python.org/downloads/
echo (marque a opcao "Add python.exe to PATH" durante a instalacao).
echo.

:end
pause
