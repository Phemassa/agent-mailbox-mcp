@echo off
rem Starts Agent Mailbox MCP (listens on 127.0.0.1:8770 only). Keep this window open.
cd /d "%~dp0"
venv\Scripts\python.exe server.py
pause
