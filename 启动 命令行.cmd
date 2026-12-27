@echo off
setlocal
pushd "%~dp0"
chcp 65001 >nul
set "factory_python=python"
if exist ".local\installed-v3" (
    set "GRADLE_USER_HOME=%CD%\.local\gradle"
    set "FACTORY_WORKSHOP="
    if exist ".local\python\python.exe" set "factory_python=%CD%\.local\python\python.exe"
)
"%factory_python%" -B -X utf8 -c "import sys; sys.exit(sys.version_info < (3,11) or sys.maxsize < 2**32)" >nul 2>&1
if errorlevel 1 goto usepy
"%factory_python%" -B -X utf8 factory.py menu
goto finish
:usepy
if not "%factory_python%"=="python" goto missing
py -3 -B -X utf8 -c "import sys; sys.exit(sys.version_info < (3,11) or sys.maxsize < 2**32)" >nul 2>&1
if errorlevel 1 goto missing
py -3 -B -X utf8 factory.py menu
goto finish
:missing
echo 请使用一键安装.cmd，或安装 Python 3.11 或更新版本（64 位）并启用 PATH。
echo https://www.python.org/downloads/
pause
goto done
:finish
if errorlevel 1 pause
:done
popd
endlocal
