#!/usr/bin/env bash
# Script de construcción para Render (y útil en cualquier servidor Linux)
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py seed   # carga datos de prueba solo si la base está vacía
