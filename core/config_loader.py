"""ConfigLoader: 讀取 parent.yaml，支援環境變數展開與路徑解析。"""

import os
import re
import yaml
from pathlib import Path
from typing import Any, Dict


class ConfigLoader:
    """加載並解析 parent.yaml 配置文件。"""
    
    def __init__(self, config_path: str):
        """初始化 ConfigLoader。
        
        Args:
            config_path: parent.yaml 的路徑
        """
        self.config_path = Path(config_path)
        self.base_dir = self.config_path.parent
        self.config: Dict[str, Any] = {}
        
    def load(self) -> Dict[str, Any]:
        """加載配置文件。
        
        Returns:
            解析後的配置字典
        """
        if not self.config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            raw_config = yaml.safe_load(f)
        
        # 展開環境變數
        self.config = self._expand_env_vars(raw_config)
        
        # 解析路徑（相對於配置文件目錄）
        self._resolve_paths()
        
        return self.config
    
    def _expand_env_vars(self, obj: Any) -> Any:
        """遞歸展開環境變數 ${VAR} 或 $VAR。
        
        Args:
            obj: 要處理的對象（可能是字典、列表或字符串）
            
        Returns:
            展開環境變數後的對象
        """
        if isinstance(obj, dict):
            return {k: self._expand_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._expand_env_vars(item) for item in obj]
        elif isinstance(obj, str):
            return self._expand_env_string(obj)
        else:
            return obj
    
    def _expand_env_string(self, s: str) -> str:
        """展開字符串中的環境變數。
        
        支援格式:
        - ${VAR}
        - ${VAR:-default}
        - $VAR (簡單格式)
        
        Args:
            s: 要處理的字符串
            
        Returns:
            展開後的字符串
        """
        # 處理 ${VAR:-default} 格式
        def replace_with_default(match):
            var_name = match.group(1)
            default_value = match.group(2) if match.group(2) else ""
            return os.environ.get(var_name, default_value)
        
        s = re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*):?-?([^}]*)\}', replace_with_default, s)
        
        # 處理簡單的 $VAR 格式
        s = re.sub(r'\$([A-Za-z_][A-Za-z0-9_]*)', lambda m: os.environ.get(m.group(1), ''), s)
        
        return s
    
    def _resolve_paths(self) -> None:
        """解析配置中的相對路徑為絕對路徑。"""
        # 解析 global.workdir
        if 'global' in self.config and 'workdir' in self.config['global']:
            workdir = self.config['global']['workdir']
            if not Path(workdir).is_absolute():
                self.config['global']['workdir'] = str(self.base_dir / workdir)
        
        # 解析 templates 路徑
        if 'templates' in self.config:
            for key, template_path in self.config['templates'].items():
                if not Path(template_path).is_absolute():
                    self.config['templates'][key] = str(self.base_dir / template_path)
        
        # 解析 services 中的 output 路徑
        if 'services' in self.config:
            for service_name, service_config in self.config['services'].items():
                if 'output' in service_config:
                    output_path = service_config['output']
                    if not Path(output_path).is_absolute():
                        self.config['services'][service_name]['output'] = str(
                            self.base_dir / output_path
                        )
    
    def get_global(self) -> Dict[str, Any]:
        """獲取全局配置。
        
        Returns:
            全局配置字典
        """
        return self.config.get('global', {})
    
    def get_templates(self) -> Dict[str, str]:
        """獲取模板配置。
        
        Returns:
            模板名稱到路徑的映射
        """
        return self.config.get('templates', {})
    
    def get_computed(self) -> Dict[str, Any]:
        """獲取計算字段配置。
        
        Returns:
            計算字段配置字典
        """
        return self.config.get('computed', {})
    
    def get_services(self) -> Dict[str, Any]:
        """獲取服務配置。
        
        Returns:
            服務配置字典
        """
        return self.config.get('services', {})
    
    def get_service(self, service_name: str) -> Dict[str, Any]:
        """獲取特定服務的配置。
        
        Args:
            service_name: 服務名稱
            
        Returns:
            服務配置字典
            
        Raises:
            KeyError: 如果服務不存在
        """
        services = self.get_services()
        if service_name not in services:
            raise KeyError(f"服務 '{service_name}' 不存在於配置中")
        return services[service_name]
