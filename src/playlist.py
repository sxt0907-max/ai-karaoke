import os
import json
from dataclasses import dataclass, asdict
from typing import List, Optional


@dataclass
class Song:
    """歌曲数据类"""
    name: str                    # 歌曲名称
    vocal_path: str             # AI翻唱人声路径
    instrumental_path: str      # 伴奏路径（可选）
    lyric_path: str             # 歌词路径（可选）
    duration: float = 0.0       # 时长（秒）
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data):
        return cls(**data)


class PlaylistManager:
    """播放列表管理器"""
    
    def __init__(self, config_path="playlist.json"):
        self.config_path = config_path
        self.songs: List[Song] = []
        self.current_index = -1
        self.load()
        
    def add_song(self, song: Song) -> bool:
        """添加歌曲"""
        # 检查是否已存在
        for s in self.songs:
            if s.vocal_path == song.vocal_path:
                return False
        
        self.songs.append(song)
        self.save()
        return True
        
    def remove_song(self, index: int) -> bool:
        """删除歌曲"""
        if 0 <= index < len(self.songs):
            self.songs.pop(index)
            # 调整当前索引
            if self.current_index >= index:
                self.current_index -= 1
            self.save()
            return True
        return False
        
    def get_song(self, index: int) -> Optional[Song]:
        """获取指定索引的歌曲"""
        if 0 <= index < len(self.songs):
            return self.songs[index]
        return None
        
    def get_current_song(self) -> Optional[Song]:
        """获取当前歌曲"""
        return self.get_song(self.current_index)
        
    def set_current_index(self, index: int):
        """设置当前索引"""
        if 0 <= index < len(self.songs):
            self.current_index = index
            
    def next_song(self) -> Optional[Song]:
        """下一首"""
        if self.songs:
            self.current_index = (self.current_index + 1) % len(self.songs)
            return self.get_current_song()
        return None
        
    def previous_song(self) -> Optional[Song]:
        """上一首"""
        if self.songs:
            self.current_index = (self.current_index - 1) % len(self.songs)
            return self.get_current_song()
        return None
        
    def move_up(self, index: int) -> bool:
        """上移歌曲"""
        if index > 0 and index < len(self.songs):
            self.songs[index], self.songs[index-1] = self.songs[index-1], self.songs[index]
            # 调整当前索引
            if self.current_index == index:
                self.current_index -= 1
            elif self.current_index == index - 1:
                self.current_index += 1
            self.save()
            return True
        return False
        
    def move_down(self, index: int) -> bool:
        """下移歌曲"""
        if index >= 0 and index < len(self.songs) - 1:
            self.songs[index], self.songs[index+1] = self.songs[index+1], self.songs[index]
            # 调整当前索引
            if self.current_index == index:
                self.current_index += 1
            elif self.current_index == index + 1:
                self.current_index -= 1
            self.save()
            return True
        return False
        
    def clear(self):
        """清空列表"""
        self.songs.clear()
        self.current_index = -1
        self.save()
        
    def get_all_songs(self) -> List[Song]:
        """获取所有歌曲"""
        return self.songs.copy()
        
    def get_song_names(self) -> List[str]:
        """获取所有歌曲名称"""
        return [s.name for s in self.songs]
        
    def get_count(self) -> int:
        """获取歌曲数量"""
        return len(self.songs)
        
    def save(self):
        """保存到文件"""
        try:
            data = {
                "songs": [s.to_dict() for s in self.songs],
                "current_index": self.current_index
            }
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving playlist: {e}")
            
    def load(self):
        """从文件加载"""
        if not os.path.exists(self.config_path):
            return
            
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            self.songs = [Song.from_dict(s) for s in data.get("songs", [])]
            self.current_index = data.get("current_index", -1)
            
            # 验证文件是否存在
            valid_songs = []
            for song in self.songs:
                if os.path.exists(song.vocal_path):
                    valid_songs.append(song)
                else:
                    print(f"Song file not found: {song.vocal_path}")
                    
            self.songs = valid_songs
            # 调整当前索引
            if self.current_index >= len(self.songs):
                self.current_index = len(self.songs) - 1
                
        except Exception as e:
            print(f"Error loading playlist: {e}")
            self.songs = []
            self.current_index = -1
