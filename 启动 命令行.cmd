@echo off
setlocal
pushd "%~dp0"
chcp 65001 >nul
python -B -X utf8 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto usepy
python -B -X utf8 factory.py menu
goto finish
:usepy
py -3 -B -X utf8 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto missing
py -3 -B -X utf8 factory.py menu
goto finish
:missing
echo 请先安装 Python 3.11 或更新版本，启用 PATH 后重新打开本文件。
echo https://www.python.org/downloads/
pause
goto done
:finish
if errorlevel 1 pause
:done
popd
endlocal
