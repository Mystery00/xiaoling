@echo off
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Moonbeam.ps1" -Size 96
if errorlevel 1 (
    echo Operation failed. See Windows.md for manual setup.
    pause
    exit /b 1
)
