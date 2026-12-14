@echo off
setlocal EnableExtensions
title Genshin Update Announcement Scrapper

cd /d "%~dp0"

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
echo.
%PYTHON% genshin_game8_scraper.py
echo.
echo Scraper process finished.
pause
goto menu

:install_requirements
cls
echo Installing packages from requirements.txt...
echo.
if not exist "requirements.txt" (
    echo [ERROR] requirements.txt was not found in this folder.
    pause
    goto menu
)
%PYTHON% -m pip install -r requirements.txt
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
