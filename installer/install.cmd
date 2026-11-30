@echo off
setlocal
"%~dp0python\python.exe" -X utf8 "%~dp0install_windows.py" %*
if errorlevel 1 (
  echo Installation failed. Keep the error and installation logs.
  pause
  exit /b 1
)
echo Installation and rendering self-test completed. Restart WorkBuddy or start a new task.
pause
