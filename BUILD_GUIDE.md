# AI 跟唱软件 - Windows 安装包制作指南

## 方法一：使用 build_exe.bat（推荐）

### 步骤 1：准备环境
1. 在 Windows 电脑上安装 Python 3.10+（https://www.python.org/downloads/）
2. 安装时勾选 "Add Python to PATH"

### 步骤 2：复制项目文件
将以下文件复制到 Windows 电脑的一个文件夹中：
- `src/` 目录（包含所有 .py 文件）
- `build_exe.bat`
- `README_USAGE.md`
- `requirements-minimal.txt`

### 步骤 3：运行打包脚本
1. 双击运行 `build_exe.bat`
2. 等待打包完成（约 2-5 分钟）
3. 打包完成后，EXE 文件会在 `release/` 目录中

### 步骤 4：分发软件
`release/` 目录中的文件可以直接分发给用户使用：
- `AI跟唱软件.exe` - 主程序
- `使用说明.txt` - 使用文档
- `requirements.txt` - 依赖列表（可选）

---

## 方法二：手动打包

### 安装依赖
```cmd
pip install pyinstaller numpy sounddevice soundfile librosa PyQt6
```

### 打包命令
```cmd
pyinstaller --name="AI跟唱软件" --windowed --onefile src/main.py
```

---

## 方法三：使用 Nuitka（更好的性能）

Nuitka 可以将 Python 编译为 C++，生成的 EXE 运行更快。

### 安装 Nuitka
```cmd
pip install nuitka
```

### 编译命令
```cmd
python -m nuitka --standalone --onefile --windows-disable-console src/main.py
```

---

## 打包注意事项

### 文件大小优化
当前打包的 EXE 文件大小约 **50-100 MB**，主要依赖：
- PyQt6: ~30 MB
- NumPy: ~20 MB
- Librosa: ~10 MB
- 其他: ~10 MB

### 减小体积的方法
1. 使用 UPX 压缩（PyInstaller 自动使用）
2. 排除不必要的模块（已排除 torch、pandas 等）
3. 使用虚拟环境，只安装必要依赖

### 常见问题

#### Q: 打包后的 EXE 无法运行？
A: 检查是否：
- 使用了正确的 Python 版本（3.10+）
- 所有依赖都已安装
- 杀毒软件没有误删

#### Q: 文件太大？
A: 这是正常的，Python + PyQt6 本身就比较大。可以考虑：
- 使用 Nuitka 编译
- 分离依赖为单独文件（不使用 --onefile）

#### Q: 如何添加图标？
A: 在 pyinstaller 命令中添加：
```cmd
--icon=icon.ico
```

---

## 发布清单

打包完成后，发布文件夹应包含：

```
release/
├── AI跟唱软件.exe      # 主程序（必需）
├── 使用说明.txt         # 使用文档（必需）
└── models/              # 模型目录（用户自行创建）
    ├── sovits/         # So-VITS 模型
    └── rvc/            # RVC 模型
```

---

## 后续更新

当软件更新时：
1. 修改代码
2. 重新运行 `build_exe.bat`
3. 分发新的 EXE 文件

用户只需替换 EXE 文件即可，配置文件和模型不会丢失。
