@echo off
rem Run Terminal Maze. On first run (or after requirements.txt changes) this
rem creates .venv and installs the packages; after that it starts straight away.
rem Arguments are passed on to maze.py, e.g. play --level 5 --seed 42
setlocal
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
    echo Creating .venv...
    py -3 -m venv .venv 2>nul || python -m venv .venv || goto :nopython
)

fc /b requirements.txt .venv\requirements.installed >nul 2>&1 || (
    echo Installing packages...
    .venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || goto :failed
    copy /y requirements.txt .venv\requirements.installed >nul
)

.venv\Scripts\python maze.py %*
exit /b %errorlevel%

:nopython
echo Python 3 is needed but wasnt found. Install it from python.org and try again.
exit /b 1

:failed
echo Installing packages failed.
exit /b 1
