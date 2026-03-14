@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"
set "REPO_ROOT=%~dp0.."

echo ============================================
echo Building FaceProcessorControlCenter (portable folder)
echo Output: dist\FaceProcessorControlCenter\
echo ============================================
echo.

REM Build the launcher EXE
python -m pip install --upgrade pyinstaller || exit /b 1

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --distpath "%REPO_ROOT%\dist" ^
  --workpath "%REPO_ROOT%\build" ^
  "%REPO_ROOT%\buildspec\FaceProcessorControlCenter.spec" || exit /b 1

set "OUT_DIR=%REPO_ROOT%\dist\FaceProcessorControlCenter"

echo.
echo Copying app_source into portable folder...
if exist "%OUT_DIR%\app_source" rmdir /s /q "%OUT_DIR%\app_source"
robocopy "%REPO_ROOT%\app_source" "%OUT_DIR%\app_source" /MIR /NFL /NDL /NJH /NJS >nul
if errorlevel 8 exit /b 1

echo Copying python_runtime into portable folder (this may take a while)...
if exist "%OUT_DIR%\python_runtime" rmdir /s /q "%OUT_DIR%\python_runtime"
robocopy "%REPO_ROOT%\python_runtime" "%OUT_DIR%\python_runtime" /MIR /NFL /NDL /NJH /NJS >nul
if errorlevel 8 exit /b 1

echo Copying env templates...
if exist "%REPO_ROOT%\.env.example" copy /y "%REPO_ROOT%\.env.example" "%OUT_DIR%\.env.example" >nul
if exist "%REPO_ROOT%\.env" copy /y "%REPO_ROOT%\.env" "%OUT_DIR%\.env" >nul

echo.
echo ============================================
echo Portable folder ready.
echo   %OUT_DIR%
echo Copy that whole folder to another PC and run:
echo   FaceProcessorControlCenter.exe
echo ============================================
echo.

endlocal
