@echo off
rem The game as an Xbox Series X. The default (series-s.cmd) asks for a Series S,
rem which runs faster on this machine.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bin\launch.ps1" -SeriesX %*
pause
