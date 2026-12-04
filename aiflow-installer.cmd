@echo off
setlocal
set "ROOT=%~dp0"
if exist "%ROOT%aiflow.cmd" (
  call "%ROOT%aiflow.cmd" installer --root "%ROOT%" --open %*
  exit /b %errorlevel%
)
if exist "%ROOT%runtime\aiflow.cmd" (
  call "%ROOT%runtime\aiflow.cmd" installer --root "%ROOT%runtime" --open %*
  exit /b %errorlevel%
)
echo aiflow launcher not found; unzip the package first.
exit /b 1
