"""TemplateRenderer: 使用 Jinja2 渲染模板，生成 child config。"""

from pathlib import Path
from typing import Any, Dict
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..plugins.filters import get_custom_filters


class TemplateRenderer:
    """渲染 Jinja2 模板生成配置文件。"""
    
    def __init__(self, template_dir: str):
        """初始化 TemplateRenderer。
        
        Args:
            template_dir: 模板目錄路徑
        """
        self.template_dir = Path(template_dir)
        
        # 設置 Jinja2 環境
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(self.template_dir.parent)),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        
        # 添加自訂過濾器
        self.jinja_env.filters.update(get_custom_filters())
    
    def render_service(
        self,
        template_path: str,
        output_path: str,
        context: Dict[str, Any],
        dry_run: bool = False
    ) -> str:
        """渲染單個服務的配置文件。
        
        Args:
            template_path: 模板文件路徑
            output_path: 輸出文件路徑
            context: 模板上下文（變數）
            dry_run: 是否為乾跑模式（不實際寫入文件）
            
        Returns:
            渲染後的內容
        """
        template_path = Path(template_path)
        
        if not template_path.exists():
            raise FileNotFoundError(f"模板文件不存在: {template_path}")
        
        # 讀取模板
        with open(template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()
        
        # 渲染模板
        template = self.jinja_env.from_string(template_content)
        rendered_content = template.render(context)
        
        # 寫入文件（如果不是乾跑模式）
        if not dry_run:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(rendered_content)
            
            print(f"✓ 生成配置文件: {output_path}")
        else:
            print(f"[乾跑] 將生成配置文件: {output_path}")
        
        return rendered_content
    
    def render_all_services(
        self,
        config: Dict[str, Any],
        service_names: list = None,
        dry_run: bool = False
    ) -> Dict[str, str]:
        """渲染所有或指定服務的配置文件。
        
        Args:
            config: 完整的配置字典
            service_names: 要渲染的服務名稱列表（None 表示全部）
            dry_run: 是否為乾跑模式
            
        Returns:
            服務名稱到渲染內容的映射
        """
        services = config.get('services', {})
        templates = config.get('templates', {})
        
        if service_names is None:
            service_names = list(services.keys())
        
        rendered = {}
        
        for service_name in service_names:
            if service_name not in services:
                print(f"⚠ 服務 '{service_name}' 不存在，跳過")
                continue
            
            service_config = services[service_name]
            template_name = service_config.get('template')
            output_path = service_config.get('output')
            
            if not template_name:
                print(f"⚠ 服務 '{service_name}' 未指定模板，跳過")
                continue
            
            if not output_path:
                print(f"⚠ 服務 '{service_name}' 未指定輸出路徑，跳過")
                continue
            
            template_path = templates.get(template_name)
            if not template_path:
                print(f"⚠ 模板 '{template_name}' 未定義，跳過")
                continue
            
            # 構建模板上下文
            context = {
                'global': config.get('global', {}),
                'env': config.get('global', {}).get('env', {}),
                'computed': config.get('computed', {}),
                'service': service_config,
                'vars': service_config.get('vars', {}),
            }
            
            try:
                content = self.render_service(
                    template_path,
                    output_path,
                    context,
                    dry_run
                )
                rendered[service_name] = content
            except Exception as e:
                print(f"✗ 渲染服務 '{service_name}' 時出錯: {e}")
                raise
        
        return rendered
