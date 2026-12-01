@echo off
chcp 65001 >nul
title GamerZone - Servidor Django
cd /d "%~dp0"

REM Crear entorno virtual la primera vez
if not exist venv (
    echo [1/4] Creando entorno virtual...
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: no se encontro Python. Instalalo desde python.org y marca "Add Python to PATH".
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat

REM Instalar dependencias solo la primera vez
if not exist venv\.instalado (
    echo [2/4] Instalando dependencias...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR instalando dependencias.
        pause
        exit /b 1
    )
    echo ok > venv\.instalado
)

echo [3/4] Preparando base de datos y datos de prueba...
python manage.py migrate --no-input
python manage.py seed

echo [4/4] Iniciando servidor en http://127.0.0.1:8000/
echo.
echo   admin / admin123   ^|   vendedor / vendedor123   ^|   cliente / cliente123
echo   (Ctrl+C para detener)
echo.
start "" http://127.0.0.1:8000/
python manage.py runserver
pause
