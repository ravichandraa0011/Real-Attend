@echo off
title Sharnbasva University - Real-Attend Server (Local Mode)
echo ================================================================
echo   Sharnbasva University - Real-Attend Smart QR Attendance
echo ================================================================
echo.
set DJANGO_DEBUG=True
set DJANGO_SESSION_COOKIE_SECURE=False
set DJANGO_CSRF_COOKIE_SECURE=False
set DJANGO_USE_LOCMEM_CACHE=True
python manage.py createcachetable 2>nul
python manage.py migrate --noinput
echo.
echo Starting local server on http://127.0.0.1:8080/ (LAN port 8080)
echo.
start "" "http://127.0.0.1:8080/"
python manage.py runserver 0.0.0.0:8080
