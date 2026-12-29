@echo off
setlocal
cd /d "%~dp0"
title Sharnbasva University - Real-Attend Server (Exam Edition)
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
set DJANGO_SESSION_COOKIE_SECURE=False
set DJANGO_CSRF_COOKIE_SECURE=False
set DJANGO_USE_LOCMEM_CACHE=False

echo Preparing database and shared cache table...
%PYTHON_EXE% manage.py createcachetable >nul 2>&1
%PYTHON_EXE% manage.py migrate --noinput

echo Ensuring 3 fixed faculty accounts + 180 student logins...
%PYTHON_EXE% manage.py seed_university --demo-fixed

echo.
echo ================================================================
echo   FIXED FACULTY LOGINS (work identically on every computer):
echo     HoD / Admin :  hod.cse          /  SU@Hod2026!
echo     Faculty 1   :  prof.rajeshwari  /  SU@Prof2026!
echo     Faculty 2   :  prof.kavitha     /  SU@Prof2026!
echo.
echo   STUDENT PORTAL (SG23CSE001 - SG23CSE180):
echo     URL         :  http://127.0.0.1:8080/student/
echo     Pattern     :  SU@CSE001! ... SU@CSE180!
echo     Full list   :  EXAM_CREDENTIALS_LOCAL.md (auto-generated)
echo ================================================================
echo.

start "" /b powershell -NoProfile -Command "for($i=0;$i -lt 30;$i++){try{$t=New-Object Net.Sockets.TcpClient('127.0.0.1',8080);$t.Close();Start-Process 'http://127.0.0.1:8080/';break}catch{Start-Sleep -Milliseconds 400}}"
%PYTHON_EXE% manage.py runserver 0.0.0.0:8080
