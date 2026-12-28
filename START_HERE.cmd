@echo off
title Mythos Discord Bot
cd /d "%~dp0"
echo Starting bot...
python mythos_discord_bot.py
if errorlevel 1 pause
