import re
import os


class LyricParser:
    """LRC 歌词解析器"""
    
    def __init__(self):
        self.lyrics = []  # [(time_ms, text), ...]
        self.current_index = 0
        
    def load(self, filepath):
        """加载 LRC 文件"""
        self.lyrics = []
        self.current_index = 0
        
        if not os.path.exists(filepath):
            return False
            
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 解析每一行
            for line in content.split('\n'):
                self._parse_line(line)
            
            # 按时间排序
            self.lyrics.sort(key=lambda x: x[0])
            return True
            
        except Exception as e:
            print(f"Error loading lyrics: {e}")
            return False
            
    def _parse_line(self, line):
        """解析单行歌词"""
        # 匹配时间标签 [mm:ss.xx] 或 [mm:ss.xxx]
        pattern = r'\[(\d{2}):(\d{2})\.(\d{2,3})\]'
        matches = re.findall(pattern, line)
        
        if matches:
            # 提取歌词文本（去掉所有时间标签）
            text = re.sub(pattern, '', line).strip()
            
            for match in matches:
                minutes = int(match[0])
                seconds = int(match[1])
                # 处理毫秒（可能是2位或3位）
                ms_str = match[2]
                if len(ms_str) == 2:
                    milliseconds = int(ms_str) * 10
                else:
                    milliseconds = int(ms_str)
                
                time_ms = minutes * 60 * 1000 + seconds * 1000 + milliseconds
                self.lyrics.append((time_ms, text))
                
    def get_current_lyric(self, position_ms):
        """获取当前位置的歌词"""
        if not self.lyrics:
            return None, None, None
            
        # 找到当前位置对应的歌词索引
        index = 0
        for i, (time_ms, _) in enumerate(self.lyrics):
            if time_ms <= position_ms:
                index = i
            else:
                break
                
        self.current_index = index
        
        # 返回前一句、当前句、后一句
        prev_lyric = self.lyrics[index - 1][1] if index > 0 else ""
        current_lyric = self.lyrics[index][1] if index < len(self.lyrics) else ""
        next_lyric = self.lyrics[index + 1][1] if index < len(self.lyrics) - 1 else ""
        
        return prev_lyric, current_lyric, next_lyric
        
    def get_progress(self, position_ms):
        """获取当前歌词的进度（0-100）"""
        if not self.lyrics or self.current_index >= len(self.lyrics) - 1:
            return 100
            
        current_time = self.lyrics[self.current_index][0]
        next_time = self.lyrics[self.current_index + 1][0]
        
        if next_time <= current_time:
            return 100
            
        progress = (position_ms - current_time) / (next_time - current_time) * 100
        return min(max(progress, 0), 100)
        
    def has_lyrics(self):
        """是否有歌词"""
        return len(self.lyrics) > 0
        
    def get_duration(self):
        """获取歌词总时长（毫秒）"""
        if not self.lyrics:
            return 0
        return self.lyrics[-1][0]


def find_lyric_file(audio_filepath):
    """根据音频文件路径查找对应的歌词文件"""
    if not audio_filepath:
        return None
        
    base_path = os.path.splitext(audio_filepath)[0]
    
    # 尝试不同的歌词文件扩展名
    for ext in ['.lrc', '.LRC', '.txt', '.TXT']:
        lyric_path = base_path + ext
        if os.path.exists(lyric_path):
            return lyric_path
            
    # 尝试同目录下的其他 LRC 文件
    audio_dir = os.path.dirname(audio_filepath)
    if audio_dir:
        for filename in os.listdir(audio_dir):
            if filename.lower().endswith('.lrc'):
                return os.path.join(audio_dir, filename)
                
    return None
