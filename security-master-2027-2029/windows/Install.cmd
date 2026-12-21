@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py.exe >nul 2>&1
if errorlevel 1 (
  python install.py %*
) else (
  py -3 install.py %*
)
if errorlevel 1 exit /b 1
echo Installation complete. Use Start.cmd.
exit /b 0
