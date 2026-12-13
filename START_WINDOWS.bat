@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
if not exist .env copy .env.example .env
set FRESH=0
if not exist db.sqlite3 set FRESH=1
.venv\Scripts\python.exe manage.py migrate
if errorlevel 1 goto fail
if "%FRESH%"=="1" .venv\Scripts\python.exe manage.py seed_demo
if errorlevel 1 goto fail
.venv\Scripts\python.exe manage.py runserver 8001
pause
exit /b
:fail
echo Setup failed. Review the error above.
pause
exit /b 1
