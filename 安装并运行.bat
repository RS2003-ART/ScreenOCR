@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 这是源码开发/测试启动方式，需要先安装 Python。
echo 如果你只想使用软件，请按 使用说明.txt 中的 GitHub Actions 步骤获取免 Python EXE。
echo.
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo 安装失败。请确认已安装 Python 3.10-3.12，并且网络可访问 PyPI。
  pause
  exit /b 1
)
py screen_ocr.py
pause
