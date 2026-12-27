#!/usr/bin/env bash
set -euo pipefail

echo "================================================================"
echo "  Sharnbasva University — Real-Attend Smart QR Attendance"
echo "================================================================"

export DJANGO_DEBUG="${DJANGO_DEBUG:-True}"
export DJANGO_SESSION_COOKIE_SECURE="${DJANGO_SESSION_COOKIE_SECURE:-False}"
export DJANGO_CSRF_COOKIE_SECURE="${DJANGO_CSRF_COOKIE_SECURE:-False}"
export DJANGO_USE_LOCMEM_CACHE="${DJANGO_USE_LOCMEM_CACHE:-True}"
export PORT="${PORT:-8080}"

python3 manage.py migrate --noinput
echo "Starting Real-Attend on http://0.0.0.0:${PORT}/"
exec python3 manage.py runserver "0.0.0.0:${PORT}"
