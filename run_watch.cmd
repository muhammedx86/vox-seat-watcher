@echo off
rem ---- settings ----
set MOVIE_URL=https://egy.voxcinemas.com/movies/dune-part-three
set CINEMA=Almaza
set EXPERIENCE=IMAX
set SEATS=3
set HOLD_COUNT=1
set CENTER_BAND=0.5
rem ------------------
cd /d E:\projectdune
echo ==== %date% %time% >> watch.log
.venv\Scripts\python.exe -I scan.py all %MOVIE_URL% --hold-best --seen seen.json >> watch.log 2>&1
