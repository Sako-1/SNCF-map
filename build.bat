@echo off
setlocal
cd /d "%~dp0"

echo.
echo  ================================
echo   SNCF-map -- Build SNCF_map.exe
echo  ================================
echo.

where python >nul 2>&1
if errorlevel 1 ( echo Python introuvable. Installez Python 3.10+ depuis python.org & pause & exit /b 1 )

echo [1/3] Creation du venv et installation des dependances...
python -m venv venv
call venv\Scripts\activate.bat
pip install -r requirements.txt --quiet
pip install pyinstaller pillow --quiet
if errorlevel 1 ( echo ERREUR installation & pause & exit /b 1 )

echo [2/3] Compilation...
pyinstaller --noconfirm --onedir --noconsole ^
  --name "SNCF_map" ^
  --collect-all customtkinter ^
  --collect-all tkintermapview ^
  --add-data "config.json;." ^
  app.py
if errorlevel 1 ( echo ERREUR PyInstaller & pause & exit /b 1 )

echo [3/3] Finalisation...
if not exist "dist\SNCF_map\data" mkdir "dist\SNCF_map\data"

echo.
echo  ================================
echo   Termine !
echo   Exe : dist\SNCF_map\SNCF_map.exe
echo  ================================
echo.
pause
