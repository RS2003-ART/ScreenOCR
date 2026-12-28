@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo 依赖安装失败
  pause
  exit /b 1
)
py -m PyInstaller --noconfirm --clean --windowed --name ScreenOCR --collect_all rapidocr_onnxruntime --collect_all onnxruntime screen_ocr.py
if errorlevel 1 (
  echo 打包失败，请查看上方错误信息
  pause
  exit /b 1
)
echo.
echo 打包完成：dist\ScreenOCR\ScreenOCR.exe
pause
