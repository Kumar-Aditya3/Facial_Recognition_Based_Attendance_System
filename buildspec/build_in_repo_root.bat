@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0"
set "REPO_ROOT=%~dp0.."

echo ============================================
echo Building FaceProcessorControlCenter (run from repo root)
echo Output: repo root\FaceProcessorControlCenter.exe
echo ============================================
echo.

python -m pip install --upgrade pyinstaller || exit /b 1

REM Ensure launcher runtime deps are available to bundle (esp. requests).
python -m pip install --upgrade requests || exit /b 1

REM If the app is currently running, stop it so we can overwrite the exe.
taskkill /im FaceProcessorControlCenter.exe /f >nul 2>nul

python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --distpath "%REPO_ROOT%" ^
  --workpath "%REPO_ROOT%\build" ^
  "%REPO_ROOT%\buildspec\FaceProcessorControlCenter.spec" || exit /b 1

REM PyInstaller will create: %REPO_ROOT%\FaceProcessorControlCenter\FaceProcessorControlCenter.exe
if not exist "%REPO_ROOT%\FaceProcessorControlCenter\_internal" (
  echo Build output not found.
  exit /b 1
)

REM Copy entire PyInstaller output into repo root so exe finds _internal next to it.
xcopy /E /Y /I /Q "%REPO_ROOT%\FaceProcessorControlCenter\*" "%REPO_ROOT%\" >nul || exit /b 1

echo.
echo ============================================
echo Done.
echo You can now copy/paste the entire repo root
echo to another PC and run:
echo   FaceProcessorControlCenter.exe
echo.
echo Required folders next to the exe:
echo   app_source\
echo   python_runtime\
echo ============================================
echo.

endlocal
