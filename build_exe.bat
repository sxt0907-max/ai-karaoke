@echo off
chcp 65001 >nul
echo ==========================================
echo    AI 跟唱软件 - Windows EXE 打包脚本
echo ==========================================
echo.

echo [1/4] 检查 Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

echo [2/4] 安装依赖...
pip install pyinstaller numpy sounddevice soundfile librosa PyQt6 -q
if errorlevel 1 (
    echo [错误] 依赖安装失败
    pause
    exit /b 1
)

echo [3/4] 开始打包...
pyinstaller ^
    --name="AI跟唱软件" ^
    --windowed ^
    --onefile ^
    --add-data="src/*.py;src" ^
    --add-data="src/so-vits/*.py;src/so-vits" ^
    --hidden-import=numpy ^
    --hidden-import=sounddevice ^
    --hidden-import=soundfile ^
    --hidden-import=librosa ^
    --hidden-import=PyQt6 ^
    --hidden-import=lyrics ^
    --hidden-import=playlist ^
    --hidden-import=ai_generator ^
    --exclude-module=torch ^
    --exclude-module=torchaudio ^
    --exclude-module=matplotlib ^
    --exclude-module=pandas ^
    src/main.py

if errorlevel 1 (
    echo [错误] 打包失败！
    pause
    exit /b 1
)

echo [4/4] 创建发布目录...
if not exist release mkdir release
xcopy /Y /E dist\* release\
copy /Y README_USAGE.md release\使用说明.txt
copy /Y requirements.txt release\

echo.
echo ==========================================
echo    打包完成！
echo ==========================================
echo.
echo 发布文件位置: release\
echo.
dir release\
echo.
pause
