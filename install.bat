@echo off
rem Double-click to install or update the skill.
title EasyEDA_Agent setup
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
if errorlevel 1 (echo Not installed, see the message above.) else (echo Done. Open Claude Code and say what board you want.)
pause
