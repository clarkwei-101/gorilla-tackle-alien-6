@echo off
rem The game as an Xbox Series S (the default on this machine: the title asks the
rem host for less work that way and the frame is measurably shorter).
rem -SeriesX asks for the Series X instead.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bin\launch.ps1" %*
pause
