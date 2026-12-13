@echo off
powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -ArgumentList '/c schtasks /Delete /TN Osprey /F & schtasks /Delete /TN Wren /F & schtasks /Delete /TN Heron /F & pause'"
