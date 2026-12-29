@echo off
setlocal
cd /d "%~dp0"
py -3.15 run_local.py --start
if errorlevel 1 pause
