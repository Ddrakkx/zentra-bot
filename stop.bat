@echo off
rem Ostanavlivaet tolko Zentra Bot (po imeni papki i bot.py), boty Gold Auto i Volt Master ne trogaet.
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -like '*zentra-bot*' -and $_.CommandLine -like '*bot.py*' -and $_.CommandLine -notlike '*deploy-pull*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" 1>nul 2>nul
echo Zentra Bot ostanovlen (esli byl zapushchen).
