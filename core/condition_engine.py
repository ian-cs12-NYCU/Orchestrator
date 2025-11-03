"""ConditionEngine: 判斷啟動時機，處理 depends_on 和 conditions。"""

from typing import Any, Dict, List, Optional
from ..plugins.conditions import check_condition


class ConditionEngine:
    """評估服務啟動條件和依賴。"""
    
    def __init__(self, config: Dict[str, Any]):
        """初始化 ConditionEngine。
        
        Args:
            config: 完整的配置字典
        """
        self.config = config
        self.services = config.get('services', {})
    
    def get_service_order(self, until_service: Optional[str] = None) -> List[str]:
        """根據依賴關係計算服務啟動順序。
        
        Args:
            until_service: 只計算到指定服務為止
            
        Returns:
            排序後的服務名稱列表
        """
        # 構建依賴圖
        dependencies = {}
        for service_name, service_config in self.services.items():
            start_when = service_config.get('start_when', {})
            depends_on = start_when.get('depends_on', [])
            dependencies[service_name] = depends_on
        
        # 拓撲排序
        ordered = []
        visited = set()
        
        def visit(name: str):
            if name in visited:
                return
            visited.add(name)
            
            for dep in dependencies.get(name, []):
                if dep in self.services:
                    visit(dep)
            
            ordered.append(name)
        
        # 如果指定了 until_service，只處理相關的服務
        if until_service:
            if until_service not in self.services:
                raise ValueError(f"服務 '{until_service}' 不存在")
            visit(until_service)
        else:
            for service_name in self.services.keys():
                visit(service_name)
        
        return ordered
    
    def check_service_conditions(
        self,
        service_name: str,
        auto_approve: bool = False
    ) -> bool:
        """檢查服務的所有啟動條件。
        
        Args:
            service_name: 服務名稱
            auto_approve: 是否自動批准確認類條件
            
        Returns:
            所有條件是否都滿足
        """
        if service_name not in self.services:
            raise ValueError(f"服務 '{service_name}' 不存在")
        
        service_config = self.services[service_name]
        start_when = service_config.get('start_when', {})
        conditions = start_when.get('conditions', [])
        
        if not conditions:
            return True
        
        print(f"\n檢查服務 '{service_name}' 的啟動條件...")
        
        # 默認策略是 all（所有條件都要滿足）
        strategy = start_when.get('strategy', 'all')
        
        results = []
        for i, condition in enumerate(conditions, 1):
            condition_type = condition.get('type')
            if not condition_type:
                print(f"  ⚠ 條件 {i} 缺少 'type' 屬性，跳過")
                continue
            
            print(f"  條件 {i}: {condition_type}")
            
            try:
                result = check_condition(condition_type, condition, auto_approve)
                results.append(result)
                
                if not result:
                    print(f"    ✗ 條件不滿足")
                    if strategy == 'all':
                        return False
                else:
                    print(f"    ✓ 條件滿足")
                    if strategy == 'any':
                        return True
            except Exception as e:
                print(f"    ✗ 檢查條件時出錯: {e}")
                results.append(False)
                if strategy == 'all':
                    return False
        
        # 根據策略返回結果
        if strategy == 'all':
            return all(results) if results else True
        elif strategy == 'any':
            return any(results) if results else False
        else:
            print(f"  ⚠ 未知的策略: {strategy}，使用默認策略 'all'")
            return all(results) if results else True
    
    def can_start_service(
        self,
        service_name: str,
        started_services: set,
        auto_approve: bool = False
    ) -> bool:
        """檢查服務是否可以啟動（依賴和條件都滿足）。
        
        Args:
            service_name: 服務名稱
            started_services: 已啟動的服務集合
            auto_approve: 是否自動批准確認類條件
            
        Returns:
            是否可以啟動
        """
        if service_name not in self.services:
            raise ValueError(f"服務 '{service_name}' 不存在")
        
        service_config = self.services[service_name]
        start_when = service_config.get('start_when', {})
        depends_on = start_when.get('depends_on', [])
        
        # 檢查依賴
        for dep in depends_on:
            if dep not in started_services:
                print(f"⚠ 服務 '{service_name}' 依賴 '{dep}'，但該服務尚未啟動")
                return False
        
        # 檢查條件
        return self.check_service_conditions(service_name, auto_approve)
