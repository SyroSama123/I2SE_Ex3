@echo off
setlocal
pushd "%~dp0.." || exit /b 1

py -m research.esp32_benchmark %*
set "RESULT=%ERRORLEVEL%"

popd
exit /b %RESULT%
