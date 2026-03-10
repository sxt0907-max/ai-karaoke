@echo off
echo ==========================================
echo     AI 跟唱软件 - 启动器
echo ==========================================
echo.

REM 检查 Python 是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/3] Python 已安装
python --version
echo.

REM 检查依赖是否安装
echo [2/3] 检查依赖...
python -c "import sounddevice" >nul 2>&1
if errorlevel 1 (
    echo 正在安装依赖...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖安装失败
        pause
        exit /b 1
    )
)
echo 依赖检查完成
echo.

REM 启动软件
echo [3/3] 启动 AI 跟唱软件...
echo.
python src/main.py

if errorlevel 1 (
    echo.
    echo [错误] 软件运行出错
    pause
)
