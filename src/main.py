# AI 跟唱软件 - 实时音频触发播放器

import sys
import numpy as np
import sounddevice as sd
import soundfile as sf
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QSlider, QFileDialog, QComboBox,
    QProgressBar, QListWidget, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QKeySequence, QAction
from PyQt6.QtWidgets import QShortcut
import os
import threading
import queue

from lyrics import LyricParser, find_lyric_file
from playlist import PlaylistManager, Song
from ai_generator import AICoverGenerator, get_generator


class AudioCaptureThread(QThread):
    """麦克风音频捕获线程"""
    volume_changed = pyqtSignal(float)
    triggered = pyqtSignal(bool)
    
    def __init__(self, threshold=0.01, sample_rate=44100):
        super().__init__()
        self.threshold = threshold
        self.sample_rate = sample_rate
        self.running = False
        self.chunk_size = 1024
        
    def set_threshold(self, value):
        self.threshold = value
        
    def run(self):
        self.running = True
        
        def audio_callback(indata, frames, time_info, status):
            if status:
                print(f"Audio status: {status}")
            # 计算音量 (RMS)
            volume = np.sqrt(np.mean(indata**2))
            self.volume_changed.emit(volume)
            # 判断是否超过阈值
            triggered = volume > self.threshold
            self.triggered.emit(triggered)
            
        try:
            with sd.InputStream(
                callback=audio_callback,
                channels=1,
                samplerate=self.sample_rate,
                blocksize=self.chunk_size
            ):
                while self.running:
                    sd.sleep(10)
        except Exception as e:
            print(f"Audio capture error: {e}")
            
    def stop(self):
        self.running = False
        self.wait()


class AudioPlayer:
    """音频播放器 - 支持人声和伴奏"""
    
    def __init__(self, sample_rate=44100):
        self.sample_rate = sample_rate
        self.vocal_data = None
        self.instrumental_data = None
        self.vocal_volume = 1.0
        self.instrumental_volume = 1.0
        self.output_volume = 1.0
        self.is_playing = False
        self.position = 0
        self.stream = None
        self.lock = threading.Lock()
        
    def load_vocal(self, filepath):
        """加载 AI 翻唱人声文件"""
        try:
            data, sr = sf.read(filepath, dtype='float32')
            if sr != self.sample_rate:
                print(f"Warning: Sample rate mismatch. Expected {self.sample_rate}, got {sr}")
            # 转换为单声道
            if len(data.shape) > 1:
                data = np.mean(data, axis=1)
            self.vocal_data = data
            self.position = 0
            return True
        except Exception as e:
            print(f"Error loading vocal: {e}")
            return False
            
    def load_instrumental(self, filepath):
        """加载伴奏文件"""
        try:
            data, sr = sf.read(filepath, dtype='float32')
            if sr != self.sample_rate:
                print(f"Warning: Sample rate mismatch. Expected {self.sample_rate}, got {sr}")
            # 转换为单声道
            if len(data.shape) > 1:
                data = np.mean(data, axis=1)
            self.instrumental_data = data
            return True
        except Exception as e:
            print(f"Error loading instrumental: {e}")
            return False
            
    def set_vocal_volume(self, volume):
        self.vocal_volume = volume
        
    def set_instrumental_volume(self, volume):
        self.instrumental_volume = volume
        
    def set_output_volume(self, volume):
        self.output_volume = volume
        
    def start(self):
        """开始播放"""
        if self.vocal_data is None:
            return False
            
        self.is_playing = True
        self.position = 0
        
        def callback(outdata, frames, time_info, status):
            if status:
                print(f"Playback status: {status}")
                
            with self.lock:
                if not self.is_playing:
                    outdata.fill(0)
                    return
                    
                # 获取当前位置的人声
                vocal_end = min(self.position + frames, len(self.vocal_data))
                vocal_chunk = self.vocal_data[self.position:vocal_end]
                
                # 获取伴奏（如果有）
                if self.instrumental_data is not None:
                    inst_end = min(self.position + frames, len(self.instrumental_data))
                    inst_chunk = self.instrumental_data[self.position:inst_end]
                    # 补齐长度
                    if len(inst_chunk) < frames:
                        inst_chunk = np.pad(inst_chunk, (0, frames - len(inst_chunk)))
                else:
                    inst_chunk = np.zeros(frames)
                    
                # 补齐人声长度
                if len(vocal_chunk) < frames:
                    vocal_chunk = np.pad(vocal_chunk, (0, frames - len(vocal_chunk)))
                    self.is_playing = False  # 播放结束
                    
                # 混音
                mixed = (vocal_chunk * self.vocal_volume + 
                        inst_chunk * self.instrumental_volume) * self.output_volume
                
                # 防止爆音
                mixed = np.clip(mixed, -1.0, 1.0)
                
                # 输出到左右声道
                outdata[:, 0] = mixed  # 左声道
                outdata[:, 1] = mixed  # 右声道
                
                self.position += frames
                
        try:
            self.stream = sd.OutputStream(
                callback=callback,
                channels=2,
                samplerate=self.sample_rate,
                blocksize=1024
            )
            self.stream.start()
            return True
        except Exception as e:
            print(f"Error starting playback: {e}")
            return False
            
    def stop(self):
        """停止播放"""
        with self.lock:
            self.is_playing = False
            self.position = 0
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
            
    def pause(self):
        """暂停播放"""
        with self.lock:
            self.is_playing = False
            
    def resume(self):
        """恢复播放"""
        with self.lock:
            if self.position < len(self.vocal_data) if self.vocal_data is not None else 0:
                self.is_playing = True


class MainWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI 跟唱软件 - SoundTrail")
        self.setGeometry(100, 100, 900, 700)
        
        # 初始化音频组件
        self.capture_thread = AudioCaptureThread()
        self.player = AudioPlayer()
        
        # 歌词解析器
        self.lyric_parser = LyricParser()
        self.lyric_timer = QTimer()
        self.lyric_timer.timeout.connect(self.update_lyrics)
        
        # 播放列表管理器
        self.playlist = PlaylistManager()
        
        # AI 生成器
        self.ai_generator = get_generator()
        
        # 状态
        self.is_triggered = False
        self.vocal_file = None
        self.instrumental_file = None
        self.lyric_file = None
        
        self.init_ui()
        self.connect_signals()
        self.load_playlist()
        self.setup_shortcuts()
        self.load_ai_models()
        
    def init_ui(self):
        """初始化界面"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        
        # 标题
        title = QLabel("🎤 AI 跟唱软件")
        title.setFont(QFont("Microsoft YaHei", 24, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # 播放列表区域
        playlist_group = QWidget()
        playlist_layout = QVBoxLayout(playlist_group)
        
        playlist_header = QHBoxLayout()
        playlist_header.addWidget(QLabel("🎵 播放列表"))
        playlist_header.addStretch()
        
        add_btn = QPushButton("➕ 添加歌曲")
        add_btn.clicked.connect(self.add_song_to_playlist)
        playlist_header.addWidget(add_btn)
        
        remove_btn = QPushButton("➖ 删除")
        remove_btn.clicked.connect(self.remove_song_from_playlist)
        playlist_header.addWidget(remove_btn)
        
        playlist_layout.addLayout(playlist_header)
        
        # 歌曲列表
        self.playlist_widget = QListWidget()
        self.playlist_widget.setMaximumHeight(150)
        self.playlist_widget.itemClicked.connect(self.on_playlist_item_clicked)
        self.playlist_widget.itemDoubleClicked.connect(self.on_playlist_item_double_clicked)
        playlist_layout.addWidget(self.playlist_widget)
        
        # 列表控制按钮
        playlist_controls = QHBoxLayout()
        
        up_btn = QPushButton("⬆ 上移")
        up_btn.clicked.connect(self.move_song_up)
        playlist_controls.addWidget(up_btn)
        
        down_btn = QPushButton("⬇ 下移")
        down_btn.clicked.connect(self.move_song_down)
        playlist_controls.addWidget(down_btn)
        
        prev_btn = QPushButton("⏮ 上一首")
        prev_btn.clicked.connect(self.play_previous_song)
        playlist_controls.addWidget(prev_btn)
        
        next_btn = QPushButton("⏭ 下一首")
        next_btn.clicked.connect(self.play_next_song)
        playlist_controls.addWidget(next_btn)
        
        playlist_layout.addLayout(playlist_controls)
        
        layout.addWidget(playlist_group)
        
        # 当前歌曲信息
        self.current_song_label = QLabel("当前歌曲: 无")
        self.current_song_label.setFont(QFont("Microsoft YaHei", 12, QFont.Weight.Bold))
        self.current_song_label.setStyleSheet("color: #2196F3;")
        layout.addWidget(self.current_song_label)
        
        # 文件选择区域
        file_group = QWidget()
        file_layout = QVBoxLayout(file_group)
        
        # 人声文件
        vocal_layout = QHBoxLayout()
        vocal_layout.addWidget(QLabel("AI 翻唱人声:"))
        self.vocal_label = QLabel("未选择文件")
        self.vocal_label.setStyleSheet("color: gray;")
        vocal_layout.addWidget(self.vocal_label)
        vocal_btn = QPushButton("选择文件")
        vocal_btn.clicked.connect(self.select_vocal)
        vocal_layout.addWidget(vocal_btn)
        file_layout.addLayout(vocal_layout)
        
        # 伴奏文件
        inst_layout = QHBoxLayout()
        inst_layout.addWidget(QLabel("伴奏文件:"))
        self.inst_label = QLabel("未选择文件 (可选)")
        self.inst_label.setStyleSheet("color: gray;")
        inst_layout.addWidget(self.inst_label)
        inst_btn = QPushButton("选择文件")
        inst_btn.clicked.connect(self.select_instrumental)
        inst_layout.addWidget(inst_btn)
        file_layout.addLayout(inst_layout)
        
        layout.addWidget(file_group)
        
        # 音量控制
        volume_group = QWidget()
        volume_layout = QVBoxLayout(volume_group)
        
        # 人声音量
        vocal_vol_layout = QHBoxLayout()
        vocal_vol_layout.addWidget(QLabel("人声音量:"))
        self.vocal_slider = QSlider(Qt.Orientation.Horizontal)
        self.vocal_slider.setRange(0, 100)
        self.vocal_slider.setValue(100)
        self.vocal_slider.valueChanged.connect(self.on_vocal_volume_changed)
        vocal_vol_layout.addWidget(self.vocal_slider)
        self.vocal_vol_label = QLabel("100%")
        vocal_vol_layout.addWidget(self.vocal_vol_label)
        volume_layout.addLayout(vocal_vol_layout)
        
        # 伴奏音量
        inst_vol_layout = QHBoxLayout()
        inst_vol_layout.addWidget(QLabel("伴奏音量:"))
        self.inst_slider = QSlider(Qt.Orientation.Horizontal)
        self.inst_slider.setRange(0, 100)
        self.inst_slider.setValue(100)
        self.inst_slider.valueChanged.connect(self.on_inst_volume_changed)
        inst_vol_layout.addWidget(self.inst_slider)
        self.inst_vol_label = QLabel("100%")
        inst_vol_layout.addWidget(self.inst_vol_label)
        volume_layout.addLayout(inst_vol_layout)
        
        # 总输出音量
        output_vol_layout = QHBoxLayout()
        output_vol_layout.addWidget(QLabel("总音量:"))
        self.output_slider = QSlider(Qt.Orientation.Horizontal)
        self.output_slider.setRange(0, 100)
        self.output_slider.setValue(80)
        self.output_slider.valueChanged.connect(self.on_output_volume_changed)
        output_vol_layout.addWidget(self.output_slider)
        self.output_vol_label = QLabel("80%")
        output_vol_layout.addWidget(self.output_vol_label)
        volume_layout.addLayout(output_vol_layout)
        
        layout.addWidget(volume_group)
        
        # 阈值控制
        threshold_layout = QHBoxLayout()
        threshold_layout.addWidget(QLabel("触发阈值:"))
        self.threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.threshold_slider.setRange(1, 50)
        self.threshold_slider.setValue(10)
        self.threshold_slider.valueChanged.connect(self.on_threshold_changed)
        threshold_layout.addWidget(self.threshold_slider)
        self.threshold_label = QLabel("0.10")
        threshold_layout.addWidget(self.threshold_label)
        layout.addLayout(threshold_layout)
        
        # 音量显示
        self.volume_bar = QProgressBar()
        self.volume_bar.setRange(0, 100)
        self.volume_bar.setValue(0)
        self.volume_bar.setTextVisible(True)
        self.volume_bar.setFormat("麦克风音量: %p%")
        layout.addWidget(self.volume_bar)
        
        # 状态显示
        self.status_label = QLabel("状态: 等待启动")
        self.status_label.setFont(QFont("Microsoft YaHei", 14))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: blue;")
        layout.addWidget(self.status_label)
        
        # 控制按钮
        btn_layout = QHBoxLayout()
        
        self.start_btn = QPushButton("▶ 启动监听")
        self.start_btn.setFont(QFont("Microsoft YaHei", 14))
        self.start_btn.setStyleSheet("background-color: #4CAF50; color: white; padding: 10px;")
        self.start_btn.clicked.connect(self.start_capture)
        btn_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("⏹ 停止")
        self.stop_btn.setFont(QFont("Microsoft YaHei", 14))
        self.stop_btn.setStyleSheet("background-color: #f44336; color: white; padding: 10px;")
        self.stop_btn.clicked.connect(self.stop_capture)
        self.stop_btn.setEnabled(False)
        btn_layout.addWidget(self.stop_btn)
        
        layout.addLayout(btn_layout)
        
        # 歌词显示区域
        lyric_group = QFrame()
        lyric_group.setStyleSheet("""
            QFrame {
                background-color: #f5f5f5;
                border-radius: 10px;
                padding: 10px;
            }
        """)
        lyric_layout = QVBoxLayout(lyric_group)
        
        # 上一句歌词
        self.prev_lyric_label = QLabel("")
        self.prev_lyric_label.setFont(QFont("Microsoft YaHei", 12))
        self.prev_lyric_label.setStyleSheet("color: #999999;")
        self.prev_lyric_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lyric_layout.addWidget(self.prev_lyric_label)
        
        # 当前歌词
        self.current_lyric_label = QLabel("等待加载歌词...")
        self.current_lyric_label.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
        self.current_lyric_label.setStyleSheet("color: #2196F3; padding: 10px;")
        self.current_lyric_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lyric_layout.addWidget(self.current_lyric_label)
        
        # 歌词进度条
        self.lyric_progress = QProgressBar()
        self.lyric_progress.setRange(0, 100)
        self.lyric_progress.setValue(0)
        self.lyric_progress.setTextVisible(False)
        self.lyric_progress.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: #e0e0e0;
                height: 4px;
            }
            QProgressBar::chunk {
                background-color: #2196F3;
            }
        """)
        lyric_layout.addWidget(self.lyric_progress)
        
        # 下一句歌词
        self.next_lyric_label = QLabel("")
        self.next_lyric_label.setFont(QFont("Microsoft YaHei", 12))
        self.next_lyric_label.setStyleSheet("color: #999999;")
        self.next_lyric_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lyric_layout.addWidget(self.next_lyric_label)
        
        layout.addWidget(lyric_group)
        
        # 歌词文件选择
        lyric_file_layout = QHBoxLayout()
        lyric_file_layout.addWidget(QLabel("歌词文件:"))
        self.lyric_label = QLabel("自动查找中...")
        self.lyric_label.setStyleSheet("color: gray;")
        lyric_file_layout.addWidget(self.lyric_label)
        lyric_btn = QPushButton("选择文件")
        lyric_btn.clicked.connect(self.select_lyric)
        lyric_file_layout.addWidget(lyric_btn)
        layout.addLayout(lyric_file_layout)
        
        # 快捷键说明
        shortcut_text = QLabel(
            "快捷键:\n"
            "空格键 - 启动/停止监听\n"
            "Ctrl+S - 启动监听 | Ctrl+E - 停止监听\n"
            "Ctrl+N - 下一首 | Ctrl+P - 上一首\n"
            "Ctrl+↑ - 增加音量 | Ctrl+↓ - 减少音量 | Ctrl+M - 静音"
        )
        shortcut_text.setStyleSheet("color: #666666; margin-top: 10px; background-color: #f0f0f0; padding: 10px; border-radius: 5px;")
        shortcut_text.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(shortcut_text)
        
        # AI 生成区域
        ai_group = QFrame()
        ai_group.setStyleSheet("""
            QFrame {
                background-color: #e3f2fd;
                border-radius: 10px;
                padding: 10px;
                border: 2px solid #2196F3;
            }
        """)
        ai_layout = QVBoxLayout(ai_group)
        
        ai_title = QLabel("🤖 AI 翻唱生成")
        ai_title.setFont(QFont("Microsoft YaHei", 14, QFont.Weight.Bold))
        ai_title.setStyleSheet("color: #1976D2;")
        ai_layout.addWidget(ai_title)
        
        # 模型选择
        model_layout = QHBoxLayout()
        model_layout.addWidget(QLabel("选择声音模型:"))
        self.model_combo = QComboBox()
        self.model_combo.setMinimumWidth(200)
        model_layout.addWidget(self.model_combo)
        
        refresh_model_btn = QPushButton("🔄 刷新")
        refresh_model_btn.clicked.connect(self.load_ai_models)
        model_layout.addWidget(refresh_model_btn)
        
        add_model_btn = QPushButton("➕ 添加模型")
        add_model_btn.clicked.connect(self.add_ai_model)
        model_layout.addWidget(add_model_btn)
        
        ai_layout.addLayout(model_layout)
        
        # 生成控制
        gen_layout = QHBoxLayout()
        
        gen_layout.addWidget(QLabel("音高调整:"))
        self.pitch_slider = QSlider(Qt.Orientation.Horizontal)
        self.pitch_slider.setRange(-12, 12)
        self.pitch_slider.setValue(0)
        self.pitch_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.pitch_slider.setTickInterval(1)
        gen_layout.addWidget(self.pitch_slider)
        self.pitch_label = QLabel("0")
        gen_layout.addWidget(self.pitch_label)
        
        self.pitch_slider.valueChanged.connect(
            lambda v: self.pitch_label.setText(str(v)))
        
        gen_btn = QPushButton("🎵 生成 AI 翻唱")
        gen_btn.setStyleSheet("""
            background-color: #4CAF50;
            color: white;
            font-weight: bold;
            padding: 8px 16px;
        """)
        gen_btn.clicked.connect(self.generate_ai_cover)
        gen_layout.addWidget(gen_btn)
        
        ai_layout.addLayout(gen_layout)
        
        # 生成状态
        self.gen_status_label = QLabel("状态: 等待生成...")
        self.gen_status_label.setStyleSheet("color: #666;")
        ai_layout.addWidget(self.gen_status_label)
        
        # 生成的文件列表
        ai_layout.addWidget(QLabel("生成的文件:"))
        self.generated_list = QListWidget()
        self.generated_list.setMaximumHeight(100)
        self.generated_list.itemDoubleClicked.connect(self.load_generated_file)
        ai_layout.addWidget(self.generated_list)
        
        layout.addWidget(ai_group)
        
        # 快捷键说明
        shortcut_text = QLabel(
            "快捷键:\n"
            "空格键 - 启动/停止监听\n"
            "Ctrl+S - 启动监听 | Ctrl+E - 停止监听\n"
            "Ctrl+N - 下一首 | Ctrl+P - 上一首\n"
            "Ctrl+↑ - 增加音量 | Ctrl+↓ - 减少音量 | Ctrl+M - 静音"
        )
        shortcut_text.setStyleSheet("color: #666666; margin-top: 10px; background-color: #f0f0f0; padding: 10px; border-radius: 5px;")
        shortcut_text.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(shortcut_text)
        
        # 使用说明
        help_text = QLabel(
            "使用说明:\n"
            "1. 添加 AI 声音模型（So-VITS/RVC）\n"
            "2. 选择原唱音频，生成 AI 翻唱\n"
            "3. 添加生成的翻唱到播放列表\n"
            "4. 启动监听，开始你的表演"
        )
        help_text.setStyleSheet("color: gray; margin-top: 10px;")
        help_text.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(help_text)
        
        layout.addStretch()
        
    def connect_signals(self):
        """连接信号"""
        self.capture_thread.volume_changed.connect(self.on_volume_changed)
        self.capture_thread.triggered.connect(self.on_triggered)
        
    def select_vocal(self):
        """选择人声文件"""
        file, _ = QFileDialog.getOpenFileName(
            self, "选择 AI 翻唱人声文件", "", 
            "音频文件 (*.wav *.mp3 *.flac *.ogg)"
        )
        if file:
            self.vocal_file = file
            self.vocal_label.setText(os.path.basename(file))
            self.vocal_label.setStyleSheet("color: green;")
            if self.player.load_vocal(file):
                QMessageBox.information(self, "成功", "人声文件加载成功！")
                # 自动查找歌词
                self.auto_load_lyric()
            else:
                QMessageBox.warning(self, "错误", "人声文件加载失败！")
                
    def select_instrumental(self):
        """选择伴奏文件"""
        file, _ = QFileDialog.getOpenFileName(
            self, "选择伴奏文件", "", 
            "音频文件 (*.wav *.mp3 *.flac *.ogg)"
        )
        if file:
            self.instrumental_file = file
            self.inst_label.setText(os.path.basename(file))
            self.inst_label.setStyleSheet("color: green;")
            if self.player.load_instrumental(file):
                QMessageBox.information(self, "成功", "伴奏文件加载成功！")
            else:
                QMessageBox.warning(self, "错误", "伴奏文件加载失败！")
                
    def select_lyric(self):
        """选择歌词文件"""
        file, _ = QFileDialog.getOpenFileName(
            self, "选择歌词文件", "", 
            "歌词文件 (*.lrc *.txt)"
        )
        if file:
            self.load_lyric_file(file)
            
    def load_lyric_file(self, filepath):
        """加载歌词文件"""
        self.lyric_file = filepath
        if self.lyric_parser.load(filepath):
            self.lyric_label.setText(os.path.basename(filepath))
            self.lyric_label.setStyleSheet("color: green;")
            self.current_lyric_label.setText("歌词加载成功！")
            return True
        else:
            self.lyric_label.setText("加载失败")
            self.lyric_label.setStyleSheet("color: red;")
            return False
            
    def auto_load_lyric(self):
        """自动查找并加载歌词"""
        if self.vocal_file:
            lyric_path = find_lyric_file(self.vocal_file)
            if lyric_path:
                self.load_lyric_file(lyric_path)
            else:
                self.lyric_label.setText("未找到歌词文件")
                self.lyric_label.setStyleSheet("color: orange;")
                
    def update_lyrics(self):
        """更新歌词显示"""
        if not self.lyric_parser.has_lyrics():
            return
            
        # 获取当前播放位置（毫秒）
        position_ms = int(self.player.position * 1000 / self.player.sample_rate)
        
        # 获取当前歌词
        prev, current, next_text = self.lyric_parser.get_current_lyric(position_ms)
        
        # 更新显示
        self.prev_lyric_label.setText(prev if prev else "")
        self.current_lyric_label.setText(current if current else "等待开始...")
        self.next_lyric_label.setText(next_text if next_text else "")
        
        # 更新进度条
        progress = self.lyric_parser.get_progress(position_ms)
        self.lyric_progress.setValue(int(progress))
                
    def on_vocal_volume_changed(self, value):
        volume = value / 100.0
        self.player.set_vocal_volume(volume)
        self.vocal_vol_label.setText(f"{value}%")
        
    def on_inst_volume_changed(self, value):
        volume = value / 100.0
        self.player.set_instrumental_volume(volume)
        self.inst_vol_label.setText(f"{value}%")
        
    def on_output_volume_changed(self, value):
        volume = value / 100.0
        self.player.set_output_volume(volume)
        self.output_vol_label.setText(f"{value}%")
        
    def on_threshold_changed(self, value):
        threshold = value / 100.0
        self.capture_thread.set_threshold(threshold)
        self.threshold_label.setText(f"{threshold:.2f}")
        
    def on_volume_changed(self, volume):
        """音量变化回调"""
        # 转换为百分比显示
        percentage = min(int(volume * 1000), 100)
        self.volume_bar.setValue(percentage)
        
    def on_triggered(self, triggered):
        """触发状态变化"""
        if triggered and not self.is_triggered:
            # 开始触发
            self.is_triggered = True
            self.status_label.setText("状态: 🎤 正在播放 AI 翻唱")
            self.status_label.setStyleSheet("color: green; font-weight: bold;")
            self.player.start()
            
        elif not triggered and self.is_triggered:
            # 停止触发
            self.is_triggered = False
            self.status_label.setText("状态: ⏸ 等待输入...")
            self.status_label.setStyleSheet("color: orange;")
            self.player.stop()
            
    def start_capture(self):
        """开始捕获"""
        if self.vocal_file is None:
            QMessageBox.warning(self, "提示", "请先选择 AI 翻唱人声文件！")
            return
            
        self.capture_thread.start()
        self.lyric_timer.start(50)  # 每 50ms 更新一次歌词
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("状态: ⏸ 等待输入...")
        self.status_label.setStyleSheet("color: orange;")
        
    def stop_capture(self):
        """停止捕获"""
        self.capture_thread.stop()
        self.player.stop()
        self.lyric_timer.stop()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("状态: 已停止")
        self.status_label.setStyleSheet("color: blue;")
        self.is_triggered = False
        self.current_lyric_label.setText("等待加载歌词...")
        
    def closeEvent(self, event):
        """关闭窗口"""
        self.stop_capture()
        self.playlist.save()
        event.accept()
        
    # ==================== 播放列表功能 ====================
    
    def load_playlist(self):
        """加载播放列表到界面"""
        self.playlist_widget.clear()
        for song in self.playlist.get_all_songs():
            self.playlist_widget.addItem(song.name)
            
    def add_song_to_playlist(self):
        """添加歌曲到播放列表"""
        # 选择人声文件
        vocal_file, _ = QFileDialog.getOpenFileName(
            self, "选择 AI 翻唱人声文件", "",
            "音频文件 (*.wav *.mp3 *.flac *.ogg)"
        )
        if not vocal_file:
            return
            
        # 获取歌曲名称
        song_name = os.path.splitext(os.path.basename(vocal_file))[0]
        
        # 自动查找伴奏和歌词
        base_path = os.path.splitext(vocal_file)[0]
        inst_file = None
        lyric_file = None
        
        # 查找伴奏
        for ext in ['_inst.wav', '_inst.mp3', '_instrumental.wav', '_instrumental.mp3']:
            if os.path.exists(base_path + ext):
                inst_file = base_path + ext
                break
                
        # 查找歌词
        lyric_file = find_lyric_file(vocal_file)
        
        # 创建歌曲对象
        song = Song(
            name=song_name,
            vocal_path=vocal_file,
            instrumental_path=inst_file or "",
            lyric_path=lyric_file or ""
        )
        
        if self.playlist.add_song(song):
            self.playlist_widget.addItem(song_name)
            QMessageBox.information(self, "成功", f"已添加歌曲: {song_name}")
        else:
            QMessageBox.warning(self, "提示", "该歌曲已存在于播放列表中！")
            
    def remove_song_from_playlist(self):
        """从播放列表删除歌曲"""
        current_row = self.playlist_widget.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "提示", "请先选择要删除的歌曲！")
            return
            
        song_name = self.playlist_widget.item(current_row).text()
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除歌曲 '{song_name}' 吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            if self.playlist.remove_song(current_row):
                self.playlist_widget.takeItem(current_row)
                
    def on_playlist_item_clicked(self, item):
        """播放列表项点击"""
        index = self.playlist_widget.row(item)
        self.playlist.set_current_index(index)
        
    def on_playlist_item_double_clicked(self, item):
        """播放列表项双击 - 加载歌曲"""
        index = self.playlist_widget.row(item)
        self.load_song_by_index(index)
        
    def load_song_by_index(self, index):
        """根据索引加载歌曲"""
        song = self.playlist.get_song(index)
        if not song:
            return
            
        # 加载人声
        self.vocal_file = song.vocal_path
        self.vocal_label.setText(os.path.basename(song.vocal_path))
        self.vocal_label.setStyleSheet("color: green;")
        self.player.load_vocal(song.vocal_path)
        
        # 加载伴奏
        if song.instrumental_path and os.path.exists(song.instrumental_path):
            self.instrumental_file = song.instrumental_path
            self.inst_label.setText(os.path.basename(song.instrumental_path))
            self.inst_label.setStyleSheet("color: green;")
            self.player.load_instrumental(song.instrumental_path)
        else:
            self.instrumental_file = None
            self.inst_label.setText("未选择文件 (可选)")
            self.inst_label.setStyleSheet("color: gray;")
            
        # 加载歌词
        if song.lyric_path and os.path.exists(song.lyric_path):
            self.load_lyric_file(song.lyric_path)
        else:
            self.auto_load_lyric()
            
        # 更新当前歌曲显示
        self.current_song_label.setText(f"当前歌曲: {song.name}")
        self.playlist.set_current_index(index)
        
    def move_song_up(self):
        """上移歌曲"""
        current_row = self.playlist_widget.currentRow()
        if current_row > 0:
            if self.playlist.move_up(current_row):
                self.load_playlist()
                self.playlist_widget.setCurrentRow(current_row - 1)
                
    def move_song_down(self):
        """下移歌曲"""
        current_row = self.playlist_widget.currentRow()
        if current_row < self.playlist_widget.count() - 1:
            if self.playlist.move_down(current_row):
                self.load_playlist()
                self.playlist_widget.setCurrentRow(current_row + 1)
                
    def play_previous_song(self):
        """播放上一首"""
        song = self.playlist.previous_song()
        if song:
            self.load_song_by_index(self.playlist.current_index)
            self.playlist_widget.setCurrentRow(self.playlist.current_index)
            
    def play_next_song(self):
        """播放下一首"""
        song = self.playlist.next_song()
        if song:
            self.load_song_by_index(self.playlist.current_index)
            self.playlist_widget.setCurrentRow(self.playlist.current_index)
            
    # ==================== AI 生成功能 ====================
    
    def load_ai_models(self):
        """加载 AI 模型列表"""
        self.model_combo.clear()
        models = self.ai_generator.get_models()
        
        if models:
            for model in models:
                self.model_combo.addItem(f"{model.name} ({model.type})", model.name)
            self.gen_status_label.setText(f"状态: 已加载 {len(models)} 个模型")
            self.gen_status_label.setStyleSheet("color: green;")
        else:
            self.model_combo.addItem("未找到模型，请先添加")
            self.gen_status_label.setText("状态: 请将 So-VITS/RVC 模型放入 models 目录")
            self.gen_status_label.setStyleSheet("color: orange;")
            
        # 刷新生成的文件列表
        self.refresh_generated_list()
        
    def add_ai_model(self):
        """添加 AI 模型"""
        dialog = QWidget()
        dialog.setWindowTitle("添加 AI 声音模型")
        
        # 选择模型文件
        model_file, _ = QFileDialog.getOpenFileName(
            self, "选择模型文件 (.pth)", "",
            "PyTorch模型 (*.pth)"
        )
        if not model_file:
            return
            
        # 选择配置文件
        config_file, _ = QFileDialog.getOpenFileName(
            self, "选择配置文件 (.json) (可选)", "",
            "JSON配置 (*.json)"
        )
        
        # 输入模型名称
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "模型名称", "请输入模型名称:")
        if not ok or not name:
            name = os.path.splitext(os.path.basename(model_file))[0]
            
        # 选择模型类型
        model_type, ok = QInputDialog.getItem(
            self, "模型类型", "选择模型类型:",
            ["sovits", "rvc"], 0, False
        )
        if not ok:
            model_type = "sovits"
            
        # 添加模型
        if self.ai_generator.add_model(name, model_file, config_file, model_type):
            QMessageBox.information(self, "成功", f"模型 '{name}' 添加成功！")
            self.load_ai_models()
        else:
            QMessageBox.warning(self, "错误", "模型添加失败，可能已存在同名模型")
            
    def generate_ai_cover(self):
        """生成 AI 翻唱"""
        # 检查是否选择了模型
        if self.model_combo.count() == 0 or self.model_combo.currentText().startswith("未找到"):
            QMessageBox.warning(self, "提示", "请先添加 AI 声音模型！")
            return
            
        model_name = self.model_combo.currentData()
        if not model_name:
            return
            
        # 选择输入音频
        input_file, _ = QFileDialog.getOpenFileName(
            self, "选择原唱音频", "",
            "音频文件 (*.wav *.mp3 *.flac *.ogg)"
        )
        if not input_file:
            return
            
        # 获取音高调整
        pitch_shift = self.pitch_slider.value()
        
        # 生成输出文件名
        input_name = os.path.splitext(os.path.basename(input_file))[0]
        output_name = f"{input_name}_{model_name}"
        
        # 更新状态
        self.gen_status_label.setText("状态: 正在生成，请稍候...")
        self.gen_status_label.setStyleSheet("color: blue;")
        QApplication.processEvents()
        
        # 生成
        try:
            output_path = self.ai_generator.generate_cover(
                model_name=model_name,
                input_audio=input_file,
                output_name=output_name,
                pitch_shift=pitch_shift
            )
            
            if output_path:
                self.gen_status_label.setText(f"状态: 生成成功！")
                self.gen_status_label.setStyleSheet("color: green;")
                
                # 询问是否添加到播放列表
                reply = QMessageBox.question(
                    self, "生成成功",
                    f"AI 翻唱已生成！\n路径: {output_path}\n\n是否添加到播放列表？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                
                if reply == QMessageBox.StandardButton.Yes:
                    self.add_generated_to_playlist(output_path)
                    
                self.refresh_generated_list()
            else:
                self.gen_status_label.setText("状态: 生成失败，请检查模型和输入文件")
                self.gen_status_label.setStyleSheet("color: red;")
                QMessageBox.warning(self, "错误", "生成失败！\n\n可能原因:\n1. 模型文件损坏\n2. 输入音频格式不支持\n3. 未安装 So-VITS 依赖")
                
        except Exception as e:
            self.gen_status_label.setText(f"状态: 生成出错 - {str(e)}")
            self.gen_status_label.setStyleSheet("color: red;")
            QMessageBox.critical(self, "错误", f"生成过程出错:\n{str(e)}")
            
    def refresh_generated_list(self):
        """刷新生成的文件列表"""
        self.generated_list.clear()
        files = self.ai_generator.get_output_files()
        for f in files:
            self.generated_list.addItem(os.path.basename(f))
            
    def load_generated_file(self, item):
        """加载生成的文件"""
        filename = item.text()
        filepath = os.path.join(self.ai_generator.output_dir, filename)
        
        if os.path.exists(filepath):
            # 作为人声加载
            self.vocal_file = filepath
            self.vocal_label.setText(filename)
            self.vocal_label.setStyleSheet("color: green;")
            self.player.load_vocal(filepath)
            self.auto_load_lyric()
            
            self.current_song_label.setText(f"当前歌曲: {os.path.splitext(filename)[0]}")
            QMessageBox.information(self, "成功", f"已加载: {filename}")
            
    def add_generated_to_playlist(self, filepath: str):
        """将生成的文件添加到播放列表"""
        filename = os.path.basename(filepath)
        song_name = os.path.splitext(filename)[0]
        
        # 查找伴奏和歌词
        base_path = os.path.splitext(filepath)[0]
        inst_file = None
        lyric_file = None
        
        # 尝试查找原唱对应的伴奏
        original_name = song_name.split('_')[0]  # 假设格式: 原唱名_模型名
        for ext in ['_inst.wav', '_inst.mp3', '_instrumental.wav', '_instrumental.mp3']:
            if os.path.exists(base_path + ext):
                inst_file = base_path + ext
                break
                
        # 查找歌词
        lyric_file = find_lyric_file(filepath)
        
        song = Song(
            name=song_name,
            vocal_path=filepath,
            instrumental_path=inst_file or "",
            lyric_path=lyric_file or ""
        )
        
        if self.playlist.add_song(song):
            self.playlist_widget.addItem(song_name)
            QMessageBox.information(self, "成功", "已添加到播放列表！")
        
    def setup_shortcuts(self):
        """设置快捷键"""
        # 空格键 - 启动/停止监听
        self.shortcut_space = QShortcut(QKeySequence("Space"), self)
        self.shortcut_space.activated.connect(self.toggle_capture)
        
        # Ctrl + S - 启动监听
        self.shortcut_start = QShortcut(QKeySequence("Ctrl+S"), self)
        self.shortcut_start.activated.connect(self.start_capture)
        
        # Ctrl + E - 停止监听
        self.shortcut_stop = QShortcut(QKeySequence("Ctrl+E"), self)
        self.shortcut_stop.activated.connect(self.stop_capture)
        
        # Ctrl + N - 下一首
        self.shortcut_next = QShortcut(QKeySequence("Ctrl+N"), self)
        self.shortcut_next.activated.connect(self.play_next_song)
        
        # Ctrl + P - 上一首
        self.shortcut_prev = QShortcut(QKeySequence("Ctrl+P"), self)
        self.shortcut_prev.activated.connect(self.play_previous_song)
        
        # Ctrl + Up - 增加人声音量
        self.shortcut_vol_up = QShortcut(QKeySequence("Ctrl+Up"), self)
        self.shortcut_vol_up.activated.connect(self.increase_vocal_volume)
        
        # Ctrl + Down - 减少人声音量
        self.shortcut_vol_down = QShortcut(QKeySequence("Ctrl+Down"), self)
        self.shortcut_vol_down.activated.connect(self.decrease_vocal_volume)
        
        # Ctrl + M - 静音/取消静音
        self.shortcut_mute = QShortcut(QKeySequence("Ctrl+M"), self)
        self.shortcut_mute.activated.connect(self.toggle_mute)
        
    def toggle_capture(self):
        """切换监听状态"""
        if self.capture_thread.running:
            self.stop_capture()
        else:
            self.start_capture()
            
    def increase_vocal_volume(self):
        """增加人声音量"""
        current = self.vocal_slider.value()
        new_value = min(current + 5, 100)
        self.vocal_slider.setValue(new_value)
        
    def decrease_vocal_volume(self):
        """减少人声音量"""
        current = self.vocal_slider.value()
        new_value = max(current - 5, 0)
        self.vocal_slider.setValue(new_value)
        
    def toggle_mute(self):
        """静音/取消静音"""
        if self.vocal_slider.value() > 0:
            self._previous_vocal_volume = self.vocal_slider.value()
            self.vocal_slider.setValue(0)
        else:
            prev = getattr(self, '_previous_vocal_volume', 100)
            self.vocal_slider.setValue(prev)


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    
    # 设置全局字体
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
