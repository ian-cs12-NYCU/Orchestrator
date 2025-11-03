"""ValueResolver: 計算動態欄位，處理 computed 與 vars 中的 Jinja 表達式。"""

import copy
from typing import Any, Dict
from jinja2 import Environment, Template, StrictUndefined

from ..plugins.filters import get_custom_filters


class ValueResolver:
    """解析和計算配置中的動態值。"""
    
    def __init__(self, config: Dict[str, Any]):
        """初始化 ValueResolver。
        
        Args:
            config: 完整的配置字典
        """
        self.config = copy.deepcopy(config)
        self.resolved_computed = {}
        
        # 設置 Jinja2 環境
        self.jinja_env = Environment(undefined=StrictUndefined)
        self.jinja_env.filters.update(get_custom_filters())
    
    def resolve(self) -> Dict[str, Any]:
        """解析所有動態值。
        
        處理順序:
        1. 解析 computed 字段
        2. 解析 services.*.vars 中的 Jinja 表達式
        
        Returns:
            解析後的配置字典
        """
        # 第一步：解析 computed 字段
        self._resolve_computed()
        
        # 第二步：解析 services 中的 vars
        self._resolve_service_vars()
        
        return self.config
    
    def _resolve_computed(self) -> None:
        """解析 computed 字段。"""
        computed = self.config.get('computed', {})
        
        # 構建初始上下文
        context = {
            'env': dict(self.config.get('global', {}).get('env', {})),
            'global': self.config.get('global', {}),
            'computed': {},
        }
        
        # 按順序解析每個 computed 字段
        for field_name, field_config in computed.items():
            try:
                resolved_value = self._compute_value(field_config, context)
                self.resolved_computed[field_name] = resolved_value
                context['computed'][field_name] = resolved_value
            except Exception as e:
                raise ValueError(f"解析 computed.{field_name} 時出錯: {e}")
    
    def _compute_value(self, field_config: Dict[str, Any], context: Dict[str, Any]) -> Any:
        """計算單個 computed 字段的值。
        
        Args:
            field_config: 字段配置（包含 fn 和 args）
            context: 當前上下文
            
        Returns:
            計算後的值
        """
        fn_name = field_config.get('fn')
        args = field_config.get('args', {})
        
        if not fn_name:
            raise ValueError("computed 字段缺少 'fn' 屬性")
        
        # 先解析 args 中的模板表達式
        resolved_args = self._resolve_template_dict(args, context)
        
        # 從自訂過濾器中獲取函數
        filters = get_custom_filters()
        if fn_name not in filters:
            raise ValueError(f"未知的計算函數: {fn_name}")
        
        fn = filters[fn_name]
        
        # 調用函數
        try:
            if isinstance(resolved_args, dict):
                return fn(**resolved_args)
            elif isinstance(resolved_args, list):
                return fn(*resolved_args)
            else:
                return fn(resolved_args)
        except Exception as e:
            raise ValueError(f"調用函數 {fn_name} 時出錯: {e}")
    
    def _resolve_service_vars(self) -> None:
        """解析 services.*.vars 中的 Jinja 表達式。"""
        services = self.config.get('services', {})
        
        for service_name, service_config in services.items():
            vars_dict = service_config.get('vars', {})
            
            # 構建服務特定的上下文
            context = {
                'env': dict(self.config.get('global', {}).get('env', {})),
                'global': self.config.get('global', {}),
                'computed': self.resolved_computed,
                'services': self.config['services'],
            }
            
            # 解析 vars
            try:
                resolved_vars = self._resolve_template_dict(vars_dict, context)
                self.config['services'][service_name]['vars'] = resolved_vars
            except Exception as e:
                raise ValueError(f"解析 services.{service_name}.vars 時出錯: {e}")
            
            # 解析 exec 中的命令和環境變數
            if 'exec' in service_config:
                try:
                    exec_config = service_config['exec']
                    resolved_exec = self._resolve_template_dict(exec_config, context)
                    self.config['services'][service_name]['exec'] = resolved_exec
                except Exception as e:
                    raise ValueError(f"解析 services.{service_name}.exec 時出錯: {e}")
            
            # 解析 start_when 中的條件
            if 'start_when' in service_config:
                try:
                    start_when = service_config['start_when']
                    resolved_start_when = self._resolve_template_dict(start_when, context)
                    self.config['services'][service_name]['start_when'] = resolved_start_when
                except Exception as e:
                    raise ValueError(f"解析 services.{service_name}.start_when 時出錯: {e}")
    
    def _resolve_template_dict(self, obj: Any, context: Dict[str, Any]) -> Any:
        """遞歸解析對象中的 Jinja2 模板表達式。
        
        Args:
            obj: 要解析的對象
            context: Jinja2 模板上下文
            
        Returns:
            解析後的對象
        """
        if isinstance(obj, dict):
            return {k: self._resolve_template_dict(v, context) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._resolve_template_dict(item, context) for item in obj]
        elif isinstance(obj, str):
            return self._resolve_template_string(obj, context)
        else:
            return obj
    
    def _resolve_template_string(self, s: str, context: Dict[str, Any]) -> Any:
        """解析單個字符串中的 Jinja2 表達式。
        
        Args:
            s: 要解析的字符串
            context: Jinja2 模板上下文
            
        Returns:
            解析後的值（可能不是字符串，如果整個字符串是單個表達式）
        """
        # 如果字符串不包含模板語法，直接返回
        if '{{' not in s and '{%' not in s:
            return s
        
        try:
            template = self.jinja_env.from_string(s)
            result = template.render(context)
            
            # 嘗試保持原始類型（如果整個字符串是單個變量引用）
            if s.strip().startswith('{{') and s.strip().endswith('}}'):
                # 這可能是一個變量引用，嘗試獲取原始值
                var_expr = s.strip()[2:-2].strip()
                try:
                    # 評估表達式以獲取原始類型
                    return self.jinja_env.compile_expression(var_expr)(**context)
                except:
                    pass
            
            return result
        except Exception as e:
            raise ValueError(f"解析模板字符串 '{s}' 時出錯: {e}")
    
    def get_resolved_computed(self) -> Dict[str, Any]:
        """獲取已解析的 computed 字段。
        
        Returns:
            已解析的 computed 字典
        """
        return self.resolved_computed
