#!/bin/bash

# AI 跟唱软件打包脚本

echo "=========================================="
echo "    AI 跟唱软件 - Windows EXE 打包"
echo "=========================================="
echo ""

# 激活虚拟环境
source venv/bin/activate

# 安装/升级 pyinstaller
pip install pyinstaller -q

echo "[1/3] 开始打包..."

# 打包命令
pyinstaller \
    --name="AI跟唱软件" \
    --windowed \
    --onefile \
    --add-data="src/*.py:src" \
    --add-data="src/so-vits/*.py:src/so-vits" \
    --hidden-import=numpy \
    --hidden-import=sounddevice \
    --hidden-import=soundfile \
    --hidden-import=librosa \
    --hidden-import=PyQt6 \
    --hidden-import=lyrics \
    --hidden-import=playlist \
    --hidden-import=ai_generator \
    --exclude-module=torch \
    --exclude-module=torchaudio \
    --exclude-module=matplotlib \
    --exclude-module=pandas \
    src/main.py

if [ $? -eq 0 ]; then
    echo ""
    echo "[2/3] 打包成功！"
    echo "输出文件: dist/AI跟唱软件.exe"
    echo ""
    echo "[3/3] 创建发布目录..."
    
    mkdir -p release
    cp -r dist/* release/
    cp README_USAGE.md release/使用说明.txt
    cp requirements.txt release/
    
    echo "发布文件已准备到 release/ 目录"
    echo ""
    echo "发布清单:"
    ls -lh release/
else
    echo ""
    echo "[错误] 打包失败！"
    exit 1
fi
