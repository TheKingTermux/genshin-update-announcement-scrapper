@echo off
setlocal EnableExtensions
title Genshin Update Announcement Scrapper

rem First try the folder containing this BAT.
set "SCRIPT_DIR=%~dp0"
if not exist "%SCRIPT_DIR%genshin_game8_scraper.py" set "SCRIPT_DIR="

rem Prefer the user's usual F: location when the BAT is launched elsewhere.
if not defined SCRIPT_DIR if exist "F:\Genshin Update\genshin_game8_scraper.py" set "SCRIPT_DIR=F:\Genshin Update\"

rem Otherwise, look for the standard Genshin Update folder on other drives.
if not defined SCRIPT_DIR (
    for %%D in (C D E F G H I J K L M N O P Q R S T U V W X Y Z) do call :check_drive %%D
)

if not defined SCRIPT_DIR (
    echo [ERROR] genshin_game8_scraper.py was not found.
    echo Put this BAT beside the Python script, or place the script in a folder named Genshin Update on an available drive.
    echo.
    pause
    exit /b 1
)

set "SCRIPT=%SCRIPT_DIR%genshin_game8_scraper.py"
cd /d "%SCRIPT_DIR%"

rem Prefer the Windows Python launcher, then fall back to python on PATH.
where py >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=py -3"
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON=python"
    ) else (
        echo [ERROR] Python was not found.
        echo Install Python 3.10 or newer, then run this file again.
        echo.
        pause
        exit /b 1
    )
)

:menu
cls
echo ================================================
echo    Genshin Update Announcement Scrapper
echo ================================================
echo.
echo  [1] Run script
echo  [2] Install requirements
echo  [0] Exit
echo.
set "CHOICE="
set /p "CHOICE=Choose an option: "

if "%CHOICE%"=="1" goto run_script
if "%CHOICE%"=="2" goto install_requirements
if "%CHOICE%"=="0" goto end
echo.
echo [WARNING] Invalid option. Please choose 1, 2, or 0.
timeout /t 2 >nul
goto menu

:run_script
cls
if not exist "%SCRIPT_DIR%config.json" echo No config.json found yet; the scraper will create it beside the Python script.
echo Checking Python version and required packages...
%PYTHON% -c "import sys, importlib.util; sys.exit(0 if sys.version_info >= (3, 10) and importlib.util.find_spec('requests') and importlib.util.find_spec('bs4') else 1)" >nul 2>nul
if errorlevel 1 (
    echo.
    echo [REQUIREMENTS NOT READY]
    echo Python 3.10+ and the packages in requirements.txt are required.
    echo Please choose option 2 to install the requirements first.
    echo Returning to the main menu...
    timeout /t 4 >nul
    goto menu
)

echo Requirements OK. Starting scraper...
echo Enter a version such as 7.0, 7.1, or 7.2 when prompted.
echo.
%PYTHON% "%SCRIPT%"
echo.
echo Scraper process finished.
pause
goto menu

:install_requirements
cls
echo Installing packages from requirements.txt...
echo.
if not exist "%SCRIPT_DIR%requirements.txt" (
    echo [ERROR] requirements.txt was not found beside the Python script.
    pause
    goto menu
)
%PYTHON% -m pip install -r "%SCRIPT_DIR%requirements.txt"
if errorlevel 1 (
    echo.
    echo [ERROR] Installation failed. Check your internet connection and pip setup.
) else (
    echo.
    echo [SUCCESS] Requirements installed.
    echo Select option 1 from the menu to run the scraper.
)
echo.
pause
goto menu

:end
echo.
echo Goodbye.
endlocal
exit /b 0

:check_drive
if defined SCRIPT_DIR exit /b 0
if exist "%~1:\Genshin Update\genshin_game8_scraper.py" set "SCRIPT_DIR=%~1:\Genshin Update\"
exit /b 0
