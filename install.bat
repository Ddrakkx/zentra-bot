@echo off
rem Zentra Bot: sozdaet .venv (esli net), stavit avtozapusk bota pri vhode v sistemu i avtodeploy s GitHub kazhdye 5 minut.
rem Rabotaet ryadom s Gold Auto i Volt Master, ne trogaya chuzhie processy.
setlocal
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set LAUNCHER=%STARTUP%\Zentra-Bot.bat

echo [1/4] Proverka .venv i zavisimostey...
if not exist "%~dp0.venv\Scripts\python.exe" (
    python -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo OSHIBKA: ne udalos sozdat .venv. Proverte, chto ustanovlen Python 3.10+.
        pause
        exit /b 1
    )
)
"%~dp0.venv\Scripts\python.exe" -m pip install -q -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo OSHIBKA: ne udalos ustanovit zavisimosti iz requirements.txt.
    pause
    exit /b 1
)

if not exist "%~dp0.env" (
    if exist "%~dp0.env.example" copy "%~dp0.env.example" "%~dp0.env" >nul
    echo VNIMANIE: sozdan .env iz shablona. Propiwite tuda BOT_TOKEN i ADMIN_CHAT_IDS, zatem zapustite install.bat snova.
    pause
    exit /b 1
)

echo [2/4] Ostanovka starogo ekzemplyara i sozdanie avtozagruzki...
call "%~dp0stop.bat"

echo @echo off> "%LAUNCHER%"
echo cd /d "%~dp0">> "%LAUNCHER%"
echo start "" /min /d "%~dp0" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0bot.py">> "%LAUNCHER%"
if not exist "%LAUNCHER%" (
    echo OSHIBKA: ne udalos sozdat "%LAUNCHER%"
    pause
    exit /b 1
)
echo Sozdan avtozapusk: %LAUNCHER%

echo [3/4] Zapusk bota...
start "" /min /d "%~dp0" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0bot.py"

echo [4/4] Nastroyka avtoobnovleniya s GitHub (kazhdye 5 minut)...
findstr /b "GH_REPO=" "%~dp0.env" >nul 2>nul
if errorlevel 1 (
    echo VNIMANIE: v .env net GH_REPO - avtodeploy propushchen.
) else (
    schtasks /create /tn "Zentra-Deploy-Pull" /tr "\"%~dp0.venv\Scripts\pythonw.exe\" \"%~dp0deploy-pull.py\"" /sc minute /mo 5 /f
    if errorlevel 1 (
        echo OSHIBKA: zadacha Planirovshchika ne sozdana. Poprobuyte zapustit ot imeni administratora.
    ) else (
        echo Avtodeploy: kazhdye 5 minut, log deploy-pull.log
    )
)

echo.
echo Gotovo! Cherez 5-10 sekund v bot.log dolzhna poyavitsya stroka "Start polling":
echo   powershell -c "Get-Content '%~dp0bot.log' -Tail 5 -Encoding UTF8"
echo Ostanovit: stop.bat ^(tolko Zentra Bot, drugie boty ne trogaet^)
echo VAZHNO: bot zhivet, poka na servere zalogen polzovatel.
pause
