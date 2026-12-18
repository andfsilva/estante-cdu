@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Iniciando Estante CDU (BU/UFSC)...
echo Nenhuma IA ou chave de API e necessaria — tudo roda localmente em Python.
echo Para encerrar o servidor, feche esta janela ou pressione Ctrl+C.
echo.
python run.py --open
pause
