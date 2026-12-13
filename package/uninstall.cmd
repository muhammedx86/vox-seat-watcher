@echo off
powershell -NoProfile -Command "Start-Process cmd -Verb RunAs -ArgumentList '/c schtasks /Delete /TN \"VOX Seat Watcher\" /F & schtasks /Delete /TN \"VOX Date Watcher\" /F & schtasks /Delete /TN \"VOX Watcher Hello\" /F & pause'"
