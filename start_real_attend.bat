@echo off
title Sharnbasva University - Real-Attend Server
echo ================================================================
echo   Sharnbasva University - Real-Attend Smart QR Attendance
echo ================================================================
echo.
python manage.py migrate --noinput
echo.
echo Starting server on http://127.0.0.1:8080/ (LAN port 8080)
echo Demo Faculty Login: username=faculty  password=SU@Faculty2026
echo.
start "" "http://127.0.0.1:8080/"
python manage.py runserver 0.0.0.0:8080
