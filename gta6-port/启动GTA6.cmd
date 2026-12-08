@echo off
REM GTA6 PC launcher. The real work is in the PowerShell script in this folder.
REM
REM This file is deliberately pure ASCII, with no BOM. cmd.exe reads a .bat in
REM the console's own code page (936 on this machine), not in UTF-8, so a
REM Chinese file name written here comes out as mojibake and the call fails
REM with something like 'ershell' is not recognized -- the leading bytes of
REM the file name eat into the word "powershell". The script is therefore
REM found by its content instead of its name, which PowerShell reads in
REM Unicode.
set "HERE=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s = Get-ChildItem -LiteralPath '%HERE%' -Filter '*.ps1' | Where-Object { (Get-Content -LiteralPath $_.FullName -Raw) -match 'run-tuned\.ps1' } | Select-Object -First 1; if (-not $s) { Write-Host 'launcher script not found'; exit 1 }; & $s.FullName @args" %*
exit /b %ERRORLEVEL%
