@echo off
cd /d %~dp0
start "" http://localhost:8765
py servidor.py || python servidor.py
pause
