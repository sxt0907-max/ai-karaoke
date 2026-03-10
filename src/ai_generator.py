"""
AI 翻唱生成管理器
集成 So-VITS / RVC 推理功能
"""

import os
import json
import subprocess
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional, List
import shutil


@dataclass
class VoiceModel:
    """声音模型数据类"""
    name: str                    # 模型名称
    model_path: str             # 模型文件路径 (.pth)
    config_path: str            # 配置文件路径 (.json)
    type: str                   # 模型类型: sovits / rvc
    description: str = ""       # 描述
    created_at: str = ""        # 创建时间
    
    def to_dict(self):
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data):
        return cls(**data)


class AICoverGenerator:
    """AI 翻唱生成器"""
    
    def __init__(self, models_dir="models"):
        self.models_dir = models_dir
        self.output_dir = "generated"
        self.models: List[VoiceModel] = []
        
        # 创建目录
        os.makedirs(models_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)
        os.makedirs(os.path.join(models_dir, "sovits"), exist_ok=True)
        os.makedirs(os.path.join(models_dir, "rvc"), exist_ok=True)
        
        self.load_models()
        
    def load_models(self):
        """加载所有模型"""
        self.models = []
        
        # 加载 So-VITS 模型
        sovits_dir = os.path.join(self.models_dir, "sovits")
        if os.path.exists(sovits_dir):
            for name in os.listdir(sovits_dir):
                model_dir = os.path.join(sovits_dir, name)
                if os.path.isdir(model_dir):
                    model_file = self._find_model_file(model_dir, ".pth")
                    config_file = self._find_model_file(model_dir, ".json")
                    
                    if model_file and config_file:
                        self.models.append(VoiceModel(
                            name=name,
                            model_path=model_file,
                            config_path=config_file,
                            type="sovits"
                        ))
                        
        # 加载 RVC 模型
        rvc_dir = os.path.join(self.models_dir, "rvc")
        if os.path.exists(rvc_dir):
            for name in os.listdir(rvc_dir):
                model_dir = os.path.join(rvc_dir, name)
                if os.path.isdir(model_dir):
                    model_file = self._find_model_file(model_dir, ".pth")
                    config_file = self._find_model_file(model_dir, ".json")
                    
                    if model_file:
                        self.models.append(VoiceModel(
                            name=name,
                            model_path=model_file,
                            config_path=config_file or "",
                            type="rvc"
                        ))
                        
    def _find_model_file(self, directory, extension):
        """在目录中查找指定扩展名的文件"""
        for file in os.listdir(directory):
            if file.endswith(extension):
                return os.path.join(directory, file)
        return None
        
    def get_models(self) -> List[VoiceModel]:
        """获取所有模型"""
        return self.models
        
    def get_model_names(self) -> List[str]:
        """获取所有模型名称"""
        return [m.name for m in self.models]
        
    def get_model(self, name: str) -> Optional[VoiceModel]:
        """根据名称获取模型"""
        for model in self.models:
            if model.name == name:
                return model
        return None
        
    def add_model(self, name: str, model_path: str, config_path: str, 
                  model_type: str = "sovits") -> bool:
        """添加新模型"""
        # 检查模型是否已存在
        if self.get_model(name):
            return False
            
        # 创建模型目录
        target_dir = os.path.join(self.models_dir, model_type, name)
        os.makedirs(target_dir, exist_ok=True)
        
        # 复制模型文件
        target_model = os.path.join(target_dir, os.path.basename(model_path))
        shutil.copy2(model_path, target_model)
        
        # 复制配置文件
        target_config = ""
        if config_path and os.path.exists(config_path):
            target_config = os.path.join(target_dir, os.path.basename(config_path))
            shutil.copy2(config_path, target_config)
            
        # 添加到列表
        self.models.append(VoiceModel(
            name=name,
            model_path=target_model,
            config_path=target_config,
            type=model_type
        ))
        
        return True
        
    def remove_model(self, name: str) -> bool:
        """删除模型"""
        model = self.get_model(name)
        if not model:
            return False
            
        # 删除目录
        model_dir = os.path.dirname(model.model_path)
        if os.path.exists(model_dir):
            shutil.rmtree(model_dir)
            
        # 从列表移除
        self.models.remove(model)
        return True
        
    def generate_cover(self, model_name: str, input_audio: str, 
                       output_name: str = None, pitch_shift: int = 0,
                       progress_callback=None) -> Optional[str]:
        """
        生成 AI 翻唱
        
        Args:
            model_name: 模型名称
            input_audio: 输入音频路径
            output_name: 输出文件名（不含扩展名）
            pitch_shift: 音高调整
            progress_callback: 进度回调函数
            
        Returns:
            输出文件路径，失败返回 None
        """
        model = self.get_model(model_name)
        if not model:
            print(f"Model not found: {model_name}")
            return None
            
        if not os.path.exists(input_audio):
            print(f"Input audio not found: {input_audio}")
            return None
            
        # 生成输出文件名
        if output_name is None:
            input_name = os.path.splitext(os.path.basename(input_audio))[0]
            output_name = f"{input_name}_cover"
            
        output_path = os.path.join(self.output_dir, f"{output_name}.wav")
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 根据模型类型选择推理方式
        if model.type == "sovits":
            return self._generate_sovits(model, input_audio, output_path, 
                                         pitch_shift, progress_callback)
        elif model.type == "rvc":
            return self._generate_rvc(model, input_audio, output_path,
                                      pitch_shift, progress_callback)
        else:
            print(f"Unknown model type: {model.type}")
            return None
            
    def _generate_sovits(self, model: VoiceModel, input_audio: str, 
                         output_path: str, pitch_shift: int,
                         progress_callback) -> Optional[str]:
        """使用 So-VITS 生成"""
        # 方法1: 如果 So-VITS 安装在本地，直接调用
        sovits_path = self._find_sovits_installation()
        
        if sovits_path and os.path.exists(sovits_path):
            return self._call_sovits_inference(sovits_path, model, input_audio, 
                                               output_path, pitch_shift, progress_callback)
        else:
            # 方法2: 使用内置简化推理（需要完整模型定义）
            print("So-VITS installation not found, using built-in inference...")
            return self._builtin_sovits_inference(model, input_audio, output_path, pitch_shift)
            
    def _generate_rvc(self, model: VoiceModel, input_audio: str,
                      output_path: str, pitch_shift: int,
                      progress_callback) -> Optional[str]:
        """使用 RVC 生成"""
        # 类似 So-VITS 的实现
        print("RVC inference not yet implemented")
        return None
        
    def _find_sovits_installation(self) -> Optional[str]:
        """查找本地 So-VITS 安装"""
        # 常见安装路径
        possible_paths = [
            "so-vits-svc",
            "../so-vits-svc",
            "../../so-vits-svc",
            os.path.expanduser("~/so-vits-svc"),
            os.path.expanduser("~/projects/so-vits-svc"),
        ]
        
        for path in possible_paths:
            if os.path.exists(path) and os.path.isdir(path):
                inference_file = os.path.join(path, "inference_main.py")
                if os.path.exists(inference_file):
                    return path
                    
        return None
        
    def _call_sovits_inference(self, sovits_path: str, model: VoiceModel,
                               input_audio: str, output_path: str,
                               pitch_shift: int, progress_callback) -> Optional[str]:
        """调用 So-VITS 推理脚本"""
        try:
            # 构建命令
            cmd = [
                sys.executable,
                os.path.join(sovits_path, "inference_main.py"),
                "--model_path", model.model_path,
                "--config_path", model.config_path,
                "--input", input_audio,
                "--output", output_path,
                "--pitch_shift", str(pitch_shift),
            ]
            
            print(f"Running: {' '.join(cmd)}")
            
            # 执行命令
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode == 0:
                print(f"Generated: {output_path}")
                return output_path
            else:
                print(f"Error: {result.stderr}")
                return None
                
        except Exception as e:
            print(f"Error calling So-VITS: {e}")
            return None
            
    def _builtin_sovits_inference(self, model: VoiceModel, input_audio: str,
                                  output_path: str, pitch_shift: int) -> Optional[str]:
        """使用内置简化推理"""
        try:
            from sovits.inference import SoVitsInference
            
            inferencer = SoVitsInference(model.model_path, model.config_path)
            
            if inferencer.model is None:
                # 模型加载失败，返回 None
                print("Failed to load model for built-in inference")
                return None
                
            success = inferencer.infer(input_audio, output_path, pitch_shift)
            
            if success:
                return output_path
            else:
                return None
                
        except Exception as e:
            print(f"Error in built-in inference: {e}")
            return None
            
    def get_output_files(self) -> List[str]:
        """获取所有生成的文件"""
        if not os.path.exists(self.output_dir):
            return []
            
        files = []
        for f in os.listdir(self.output_dir):
            if f.endswith(('.wav', '.mp3', '.flac')):
                files.append(os.path.join(self.output_dir, f))
                
        return sorted(files)


# 全局实例
_generator = None

def get_generator() -> AICoverGenerator:
    """获取全局生成器实例"""
    global _generator
    if _generator is None:
        _generator = AICoverGenerator()
    return _generator
