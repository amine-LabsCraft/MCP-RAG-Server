@echo off
setlocal
rem Works from any folder. Keep stdout clean: it carries the MCP messages.
set "PROJECT=%~dp0"
set "PY=%PROJECT%.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%PROJECT%..\.venv\Scripts\python.exe"
if not exist "%PY%" goto :no_python
cd /d "%PROJECT%"
"%PY%" -m mcp_server
exit /b %ERRORLEVEL%

:no_python
echo No .venv found in "%PROJECT%" or its parent folder. 1>&2
exit /b 1
