@echo off
REM ============================================================================
REM NYVORA Agent Installer for Windows (CMD wrapper)
REM ============================================================================
REM This batch file launches the PowerShell installer for users running CMD.
REM
REM NYVORA ships no hosted installer endpoint: run install.cmd from inside a
REM trusted local NYVORA source checkout (it invokes scripts\install.ps1 from
REM the current directory's checkout tree via the relative path below when
REM present), or set NYVORA_REPO_URL and run scripts\install.ps1 directly.
REM ============================================================================

echo.
echo  NYVORA Agent Installer
echo  Launching PowerShell installer...
echo.

if exist "%~dp0install.ps1" (
    powershell -ExecutionPolicy ByPass -NoProfile -File "%~dp0install.ps1"
) else (
    echo Installation failed. install.ps1 was not found next to install.cmd.
    echo Run this wrapper from inside a NYVORA source checkout.
    pause
    exit /b 1
)

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo  Installation failed. Please try running PowerShell directly:
    echo    powershell -ExecutionPolicy ByPass -File "%~dp0install.ps1"
    pause
    exit /b 1
)
