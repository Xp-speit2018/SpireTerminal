@echo off
setlocal
cd /d "%~dp0"
title Spire Terminal
chcp 65001 >nul
"runtime\python.exe" -B -X utf8 src\spire_client.py %*
if errorlevel 1 pause
