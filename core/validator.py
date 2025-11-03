"""Validator: 使用 JSON Schema 驗證配置文件。"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
try:
    import jsonschema
    from jsonschema import validate, ValidationError
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


class Validator:
    """驗證配置文件是否符合 JSON Schema。"""
    
    def __init__(self, schema_dir: str):
        """初始化 Validator。
        
        Args:
            schema_dir: JSON Schema 文件目錄
        """
        if not HAS_JSONSCHEMA:
            print("⚠ jsonschema 未安裝，驗證功能將被跳過")
        
        self.schema_dir = Path(schema_dir)
        self.schemas: Dict[str, Dict] = {}
    
    def load_schema(self, schema_name: str) -> Dict[str, Any]:
        """加載 JSON Schema。
        
        Args:
            schema_name: Schema 名稱（不含 .json 後綴）
            
        Returns:
            Schema 字典
        """
        if schema_name in self.schemas:
            return self.schemas[schema_name]
        
        schema_path = self.schema_dir / f"{schema_name}.schema.json"
        
        if not schema_path.exists():
            print(f"⚠ Schema 文件不存在: {schema_path}")
            return {}
        
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema = json.load(f)
        
        self.schemas[schema_name] = schema
        return schema
    
    def validate_config(
        self,
        config: Dict[str, Any],
        schema_name: str
    ) -> tuple[bool, Optional[str]]:
        """驗證配置是否符合 Schema。
        
        Args:
            config: 要驗證的配置字典
            schema_name: Schema 名稱
            
        Returns:
            (驗證是否通過, 錯誤信息)
        """
        if not HAS_JSONSCHEMA:
            return True, None
        
        schema = self.load_schema(schema_name)
        if not schema:
            return True, None
        
        try:
            validate(instance=config, schema=schema)
            return True, None
        except ValidationError as e:
            return False, str(e)
    
    def validate_parent(self, config: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """驗證 parent.yaml 配置。
        
        Args:
            config: parent 配置字典
            
        Returns:
            (驗證是否通過, 錯誤信息)
        """
        return self.validate_config(config, "parent")
    
    def validate_service_output(
        self,
        service_name: str,
        output_path: str,
        schema_name: Optional[str] = None
    ) -> tuple[bool, Optional[str]]:
        """驗證服務生成的配置文件。
        
        Args:
            service_name: 服務名稱
            output_path: 輸出文件路徑
            schema_name: Schema 名稱（默認使用服務名稱）
            
        Returns:
            (驗證是否通過, 錯誤信息)
        """
        if not HAS_JSONSCHEMA:
            return True, None
        
        output_path = Path(output_path)
        if not output_path.exists():
            return False, f"輸出文件不存在: {output_path}"
        
        # 根據文件擴展名決定如何加載
        if output_path.suffix in ['.yaml', '.yml']:
            import yaml
            with open(output_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
        elif output_path.suffix == '.json':
            with open(output_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        elif output_path.suffix == '.env':
            # .env 文件不需要驗證結構
            return True, None
        else:
            return True, None  # 未知格式，跳過驗證
        
        schema_name = schema_name or service_name
        return self.validate_config(config, schema_name)
    
    def validate_all_services(
        self,
        config: Dict[str, Any],
        service_names: Optional[List[str]] = None
    ) -> Dict[str, tuple[bool, Optional[str]]]:
        """驗證所有或指定服務的配置文件。
        
        Args:
            config: 完整的配置字典
            service_names: 要驗證的服務名稱列表（None 表示全部）
            
        Returns:
            服務名稱到驗證結果的映射
        """
        services = config.get('services', {})
        
        if service_names is None:
            service_names = list(services.keys())
        
        results = {}
        
        for service_name in service_names:
            if service_name not in services:
                results[service_name] = (False, f"服務 '{service_name}' 不存在")
                continue
            
            service_config = services[service_name]
            output_path = service_config.get('output')
            
            if not output_path:
                results[service_name] = (False, "未指定輸出路徑")
                continue
            
            results[service_name] = self.validate_service_output(
                service_name,
                output_path
            )
        
        return results
