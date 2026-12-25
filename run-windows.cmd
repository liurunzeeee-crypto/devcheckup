@echo off
setlocal EnableExtensions
set "PYTHONUTF8=1"
set "SCRIPT=%~dp0env_check.py"
set "PY="
set "AUTO_OPEN="
if "%~1"=="" set "AUTO_OPEN=--open-report --no-pause"

rem --- 1) Python commands on PATH -------------------------------------------
rem Invoke launchers directly instead of capturing sys.executable via for /f:
rem piped UTF-8 output decoded as ANSI/GBK corrupts non-ASCII paths (e.g. CN username).
call py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if not errorlevel 1 goto :run_py

call python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if not errorlevel 1 goto :run_python

call python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if not errorlevel 1 goto :run_python3

rem --- 2) Common install locations (native cmd paths, encoding-safe) --------
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if not defined PY call :try_exe "%%~fD\python.exe"
if defined PY goto :run
for /d %%D in ("%ProgramFiles%\Python3*") do if not defined PY call :try_exe "%%~fD\python.exe"
if defined PY goto :run
call :try_exe "%USERPROFILE%\miniconda3\python.exe"
if defined PY goto :run
call :try_exe "%USERPROFILE%\anaconda3\python.exe"
if defined PY goto :run
call :try_exe "%LOCALAPPDATA%\miniconda3\python.exe"
if defined PY goto :run
call :try_exe "%LOCALAPPDATA%\anaconda3\python.exe"
if defined PY goto :run
call :try_exe "%USERPROFILE%\scoop\apps\python\current\python.exe"
if defined PY goto :run
for /d %%D in ("%USERPROFILE%\.pyenv\pyenv-win\versions\*") do if not defined PY call :try_exe "%%~fD\python.exe"
if defined PY goto :run
for /d %%D in ("%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3*") do if not defined PY call :try_exe "%%~fD\python.exe"
if defined PY goto :run
rem DSH (DeepSeek Harness) may ship a bundled Python runtime.
for /d %%D in ("%USERPROFILE%\.dsh\dsh-runtimes\*") do if not defined PY call :try_exe "%%~fD\dependencies\python\python.exe"
if defined PY goto :run
goto :no_python

:run_py
call py -3 "%SCRIPT%" %* %AUTO_OPEN%
goto :done

:run_python
call python "%SCRIPT%" %* %AUTO_OPEN%
goto :done

:run_python3
call python3 "%SCRIPT%" %* %AUTO_OPEN%
goto :done

:run
"%PY%" "%SCRIPT%" %* %AUTO_OPEN%
goto :done

:done
set "RC=%ERRORLEVEL%"
if "%~1"=="" if not defined ENV_CHECK_NO_PAUSE pause
exit /b %RC%

:try_exe
if defined PY exit /b 0
if not exist "%~1" exit /b 0
"%~1" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=%~1"
exit /b 0

:no_python
rem Python 3.8+ is unavailable. First try a local, directory-contained
rem bootstrap (reuse bundled .runtime or download embeddable Python into it).
set "PSEXE=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PSEXE%" set "PSEXE=powershell.exe"
if not exist "%~dp0bootstrap-windows.ps1" goto :no_python_fallback
"%PSEXE%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap-windows.ps1" %*
set "RC=%ERRORLEVEL%"
if "%RC%"=="42" goto :no_python_fallback
if "%~1"=="" if not defined ENV_CHECK_NO_PAUSE pause
exit /b %RC%

:no_python_fallback
rem Local bootstrap failed or was disabled. Use the built-in PowerShell
rem quick report so the machine still gets a useful result.
if not exist "%~dp0fallback-windows.ps1" goto :no_python_static
"%PSEXE%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0fallback-windows.ps1" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Fallback report failed with exit code %RC%. Install Python 3.8+ from https://www.python.org/downloads/windows/ and run this file again.
if "%~1"=="" if not defined ENV_CHECK_NO_PAUSE pause
exit /b %RC%

:no_python_static
echo.
echo [Python 3.8+ was not found and the PowerShell fallback file is missing]
echo Install Python 3.10+ from https://www.python.org/downloads/windows/
echo Tick "Add python.exe to PATH" during setup, then run this file again.
echo Or run in PowerShell: winget install -e --id Python.Python.3.12
echo.
if "%~1"=="" if not defined ENV_CHECK_NO_PAUSE pause
exit /b 3
