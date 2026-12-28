@echo off
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  echo frontend\dist not found. Run "yarn install" and "yarn build" in frontend first.
  pause
  exit /b 1
)
uv sync --group build
if errorlevel 1 goto failed
uv run --no-sync pyinstaller --noconfirm --clean radio-library.spec
if errorlevel 1 goto failed
echo.
echo Done: dist\rajirai\rajirai.exe
explorer "dist\rajirai"
pause
exit /b 0

:failed
echo.
echo Build failed. If rajirai.exe is running, close it and try again.
pause
exit /b 1
