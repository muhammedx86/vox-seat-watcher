@echo off
set MOVIE_URL=https://egy.voxcinemas.com/movies/dune-part-three
cd /d E:\projectdune
echo ==== %date% %time% >> dates.log
.venv\Scripts\python.exe -I dates.py %MOVIE_URL% >> dates.log 2>&1
