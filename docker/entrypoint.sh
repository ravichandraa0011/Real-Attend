#!/bin/sh
set -eu

echo "[Real-Attend] Applying database migrations..."
python manage.py migrate --noinput

echo "[Real-Attend] Collecting static assets..."
python manage.py collectstatic --noinput --clear

echo "[Real-Attend] Starting Gunicorn on 0.0.0.0:${PORT:-8080}..."
exec gunicorn QR_Attendance_System.wsgi:application \
    --bind "0.0.0.0:${PORT:-8080}" \
    --workers "${GUNICORN_WORKERS:-3}" \
    --threads "${GUNICORN_THREADS:-2}" \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
