@echo off
title Stop Mythos Discord Bot
cd /d "%~dp0"
for /f "tokens=2" %%a in ('tasklist /FI "IMAGENAME eq python.exe" /FO LIST ^| findstr /i "PID"') do (
  wmic process where "ProcessId=%%a" get CommandLine 2>nul | findstr /i "mythos_discord_bot.py" >nul && taskkill /PID %%a /F >nul
)
echo Bot stopped.
timeout /t 2 /nobreak >nul