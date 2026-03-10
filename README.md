# AI 翻唱软件 - 完整版

## 功能特性

### 核心功能
- ✅ 麦克风音量实时检测
- ✅ 阈值触发播放 AI 翻唱
- ✅ 伴奏混合（独立音量控制）
- ✅ 歌词同步显示（LRC 格式）

### 播放列表
- ✅ 多首歌曲管理
- ✅ 上一首/下一首切换
- ✅ 歌曲排序
- ✅ 自动查找伴奏和歌词

### AI 翻唱生成
- ✅ 集成 So-VITS 4.1 推理
- ✅ 支持 RVC 模型
- ✅ 音高调整
- ✅ 批量生成管理

### 快捷键
- 空格键 - 启动/停止监听
- Ctrl+S - 启动监听
- Ctrl+E - 停止监听
- Ctrl+N - 下一首
- Ctrl+P - 上一首
- Ctrl+↑ - 增加音量
- Ctrl+↓ - 减少音量
- Ctrl+M - 静音

## 安装步骤

### 1. 安装 Python 3.10+
https://www.python.org/downloads/

### 2. 克隆 So-VITS（可选，用于完整功能）
```bash
git clone https://github.com/svc-develop-team/so-vits-svc.git
cd so-vits-svc
pip install -r requirements.txt
```

### 3. 安装本软件依赖
```bash
cd ai-karaoke
pip install -r requirements.txt
```

### 4. 运行
```bash
python src/main.py
```

## 使用流程

### 方式 1：使用预生成的 AI 翻唱
1. 准备 AI 翻唱好的音频文件（用 So-VITS/RVC 生成）
2. 添加到播放列表
3. 启动监听，开始演唱

### 方式 2：在软件内生成 AI 翻唱
1. 训练好的 So-VITS/RVC 模型放入 `models` 目录
2. 在软件中点击"添加模型"
3. 选择原唱音频，点击"生成 AI 翻唱"
4. 生成完成后添加到播放列表
5. 启动监听，开始演唱

## 目录结构

```
ai-karaoke/
├── src/
│   ├── main.py              # 主程序
│   ├── lyrics.py            # 歌词解析
│   ├── playlist.py          # 播放列表
│   ├── ai_generator.py      # AI 生成管理
│   └── so-vits/             # So-VITS 相关
│       └── inference.py     # 推理模块
├── models/                  # AI 模型目录
│   ├── sovits/             # So-VITS 模型
│   └── rvc/                # RVC 模型
├── generated/              # 生成的翻唱文件
├── requirements.txt
└── start.bat
```

## 模型准备

### So-VITS 模型
将训练好的模型文件放入 `models/sovits/模型名/` 目录：
```
models/sovits/
└── 我的声音/
    ├── G_xxx.pth          # 模型文件
    └── config.json        # 配置文件
```

### RVC 模型
将训练好的模型文件放入 `models/rvc/模型名/` 目录：
```
models/rvc/
└── 我的声音/
    ├── 模型名.pth         # 模型文件
    └── 可选的配置文件.json
```

## 注意事项

1. **GPU 要求**：生成 AI 翻唱需要 NVIDIA GPU，显存 4GB+
2. **模型训练**：需要提前用 So-VITS/RVC 训练好声音模型
3. **推理速度**：CPU 生成较慢，建议使用 GPU
4. **文件格式**：支持 WAV、MP3、FLAC、OGG

## 常见问题

### Q: 生成按钮点击后没有反应？
A: 检查是否正确放置了模型文件，以及是否安装了 PyTorch。

### Q: 生成的音频质量不好？
A: 检查输入音频质量，以及模型训练是否充分。

### Q: 如何训练自己的声音模型？
A: 参考 So-VITS 或 RVC 的官方文档，需要准备 1-2 小时干声。

## 许可证

MIT License
