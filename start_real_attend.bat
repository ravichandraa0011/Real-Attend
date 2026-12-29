@echo off
setlocal
cd /d "%~dp0"
title Sharnbasva University - Real-Attend Server (Local Mode)
echo ================================================================
echo   Sharnbasva University - Real-Attend Smart QR Attendance
echo ================================================================
echo.

set "PYTHON_EXE=python"
if exist ".venv\Scripts\python.exe" set "PYTHON_EXE=.venv\Scripts\python.exe"

%PYTHON_EXE% -c "import django, qrcode, PIL" >nul 2>&1
if errorlevel 1 (
    echo Installing required Python packages from requirements.txt...
    %PYTHON_EXE% -m pip install -r requirements.txt
)

set DJANGO_DEBUG=True
REM Local demo simulator enabled strictly on local launcher only
set DEMO_MODE=True
set DJANGO_SESSION_COOKIE_SECURE=False
set DJANGO_CSRF_COOKIE_SECURE=False
set DJANGO_USE_LOCMEM_CACHE=False

echo Preparing database and shared cache table...
%PYTHON_EXE% manage.py createcachetable >nul 2>&1
%PYTHON_EXE% manage.py migrate --noinput

echo Ensuring local demo roster and faculty accounts...
%PYTHON_EXE% manage.py create_demo_accounts

echo.
echo ================================================================
echo   Local server starting on http://127.0.0.1:8080/
echo   Faculty & student credentials are stored ONLY in local_secrets\
echo   (never committed to git).
echo ================================================================
echo.

start "" /b powershell -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$t=New-Object Net.Sockets.TcpClient('127.0.0.1',8080);$t.Close();Start-Process 'http://127.0.0.1:8080/';break}catch{Start-Sleep -Milliseconds 400}}"
%PYTHON_EXE% manage.py runserver 0.0.0.0:8080
