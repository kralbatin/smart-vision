@echo off
setlocal
pushd "%~dp0"
py -3.10 -c "import sys" >nul 2>&1
if errorlevel 1 goto pythonpath
py -3.10 -B "run_daily.py" %*
goto finish
:pythonpath
python -c "import sys" >nul 2>&1
if errorlevel 1 goto missing
python -B "run_daily.py" %*
:finish
if errorlevel 1 pause
popd
exit /b
:missing
echo Python bulunamadi. Projenin Python 3.10 ortamini kontrol edin.
pause
popd
exit /b 1
