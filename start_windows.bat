@echo off
rem One-click (re)start of the background site (Task Scheduler BPHelper + Tailscale Funnel).
rem This file is ASCII only on purpose: cmd.exe garbles UTF-8 Chinese text in batch files.
rem The real work (with Chinese messages) is in windows\start.ps1. It asks for administrator rights.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\start.ps1"
