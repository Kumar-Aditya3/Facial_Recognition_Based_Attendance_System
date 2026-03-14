@echo off
setlocal EnableExtensions

cd /d "%~dp0"
set REPO_ROOT=%~dp0..
set SRC_DIR=%REPO_ROOT%\source_code

python -m pip install --upgrade pyinstaller || exit /b 1

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --distpath "%REPO_ROOT%\dist" ^
  --workpath "%REPO_ROOT%\build" ^
  "%REPO_ROOT%\buildspec\FaceProcessorControlCenter.spec"

echo.
echo Build output:
echo   dist\FaceProcessorControlCenter\FaceProcessorControlCenter.exe
echo Copy the whole dist\FaceProcessorControlCenter folder to another PC.
echo.

endlocal
