@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
set "RUNTIME=%ROOT%runtime"
set "PASS="
set "ZIP="
set "NO_VERIFY="
set "PRINT_PLAN="

:parse
if "%~1"=="" goto parsed
if /I "%~1"=="--print-plan" (
  set "PRINT_PLAN=1"
  shift
  goto parse
)
if /I "%~1"=="--runtime-zip" (
  set "ZIP=%~2"
  shift
  shift
  goto parse
)
if /I "%~1"=="--no-verify" (
  set "NO_VERIFY=1"
  shift
  goto parse
)
set "PASS=%PASS% %~1"
shift
goto parse

:parsed
if defined PRINT_PLAN goto print_plan
if exist "%RUNTIME%\aiflow.cmd" goto run
call :resolve_version
if errorlevel 1 exit /b 1

echo [aiflow] runtime not found: %RUNTIME%
if defined ZIP goto have_zip
set "ZIP=%TEMP%\aiflow-runtime-%VER%.zip"
if exist "%ZIP%" goto have_zip
echo [aiflow] downloading %URL%
where curl >nul 2>nul
if errorlevel 1 (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri '%URL%' -OutFile '%ZIP%' } catch { exit 1 }"
) else (
  curl.exe -fL --retry 3 --connect-timeout 20 -o "%ZIP%" "%URL%"
)
if errorlevel 1 goto download_failed

:have_zip
if defined NO_VERIFY goto extract
set "SHAFILE=%ZIP%.sha256"
if not exist "%SHAFILE%" (
  where curl >nul 2>nul
  if errorlevel 1 (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri '%URL%.sha256' -OutFile '%SHAFILE%' } catch { exit 1 }"
  ) else (
    curl.exe -fsSL -o "%SHAFILE%" "%URL%.sha256"
  )
)
if not exist "%SHAFILE%" (
  echo ERROR: cannot fetch %URL%.sha256; use --no-verify for a trusted local zip.
  exit /b 1
)
set "EXPECTED="
for /f "usebackq tokens=1" %%h in ("%SHAFILE%") do if not defined EXPECTED set "EXPECTED=%%h"
set "ACTUAL="
for /f "usebackq" %%h in (`powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath '%ZIP%').Hash"`) do set "ACTUAL=%%h"
if /I not "%ACTUAL%"=="%EXPECTED%" (
  echo ERROR: sha256 mismatch for %ZIP%
  echo        expected: %EXPECTED%
  echo        actual:   %ACTUAL%
  exit /b 1
)
echo [aiflow] sha256 OK

:extract
if not exist "%RUNTIME%" mkdir "%RUNTIME%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%ZIP%' -DestinationPath '%ROOT%' -Force"
if not exist "%RUNTIME%\aiflow.cmd" (
  tar -xf "%ZIP%" -C "%ROOT%"
)
if not exist "%RUNTIME%\aiflow.cmd" (
  echo ERROR: archive does not contain runtime\aiflow.cmd
  exit /b 1
)

:run
if exist "%ROOT%pyproject.toml" if exist "%ROOT%aiflow\cli.py" set "AIFLOW_DEV_REPO=%ROOT%"
call "%RUNTIME%\aiflow.cmd" installer --root "%RUNTIME%" --open %PASS%
exit /b %errorlevel%

:print_plan
call :resolve_version
if errorlevel 1 exit /b 1
echo runtime: %RUNTIME%
echo asset:   %ASSET%
echo url:     %URL%
exit /b 0

:download_failed
echo ERROR: download failed: %URL%
echo        download it manually and run:
echo        %~nx0 --runtime-zip ^<path^> --no-verify
exit /b 1

:resolve_version
set "VER="
for /f "usebackq tokens=2 delims== " %%v in (`findstr /r /c:"^version" "%ROOT%pyproject.toml"`) do set "VER=%%~v"
if not defined VER (
  echo ERROR: cannot read version from %ROOT%pyproject.toml
  exit /b 1
)
set "ASSET=aiflow-%VER%-green-pure-windows-x86_64-cp311.zip"
set "URL=https://github.com/ChenMJack/aiflow-os/releases/download/v%VER%/%ASSET%"
exit /b 0
