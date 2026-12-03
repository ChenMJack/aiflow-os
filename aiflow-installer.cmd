@echo off
setlocal
set "ROOT=%~dp0"
if exist "%ROOT%aiflow.cmd" (
  call "%ROOT%aiflow.cmd" installer --root "%ROOT%" --open %*
  exit /b %errorlevel%
)
if exist "%ROOT%.venv\Scripts\aiflow.exe" (
  "%ROOT%.venv\Scripts\aiflow.exe" installer --root "%ROOT%" --open %*
  exit /b %errorlevel%
)
echo aiflow launcher not found; unzip the package first.
exit /b 1
