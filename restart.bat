@echo off
rem Perezapusk Zentra Bot posle obnovleniya. Bez pause: ego zovet deploy-pull.py
call "%~dp0stop.bat" >nul
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" /min "%~dp0.venv\Scripts\pythonw.exe" "%~dp0bot.py"
) else (
    start "" /min pythonw "%~dp0bot.py"
)
