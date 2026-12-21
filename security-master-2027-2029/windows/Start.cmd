@echo off
setlocal
cd /d "%LOCALAPPDATA%\SecurityStudyDesk\current" || exit /b 1
set "PYTHONUTF8=1"
echo Open http://127.0.0.1:8765/ in your browser. Press Ctrl+C to stop.
where py.exe >nul 2>&1
if errorlevel 1 (
  python collection.py serve
) else (
  py -3 collection.py serve
)
