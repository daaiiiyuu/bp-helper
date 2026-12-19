@echo off
rem One-click update for Windows (git pull, pip install, migrate, restart site).
rem This file is ASCII only on purpose: cmd.exe garbles UTF-8 Chinese text in batch files.
rem The real work (with Chinese messages) is in windows\update.ps1. It asks for administrator rights.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\update.ps1"
