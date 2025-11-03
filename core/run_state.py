"""RunState: 管理 runs/<timestamp>/ 目錄，保存日誌與配置快照。"""

import os
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


class RunState:
    """管理單次執行的狀態和日誌。"""
    
    def __init__(self, base_dir: str, run_id: Optional[str] = None):
        """初始化 RunState。
        
        Args:
            base_dir: 基礎目錄（通常是配置文件所在目錄）
            run_id: 運行 ID（默認使用時間戳）
        """
        self.base_dir = Path(base_dir)
        self.runs_dir = self.base_dir / "runs"
        
        # 創建運行 ID
        if run_id is None:
            run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        self.run_id = run_id
        self.run_dir = self.runs_dir / run_id
        
        # 創建運行目錄
        self.run_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"運行目錄: {self.run_dir}")
    
    def save_config_snapshot(self, config: Dict[str, Any]) -> None:
        """保存配置快照。
        
        Args:
            config: 配置字典
        """
        snapshot_path = self.run_dir / "config_snapshot.json"
        with open(snapshot_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"✓ 配置快照已保存: {snapshot_path}")
    
    def save_generated_files(self, generated_dir: str) -> None:
        """複製生成的配置文件到運行目錄。
        
        Args:
            generated_dir: 生成文件的目錄
        """
        generated_dir = Path(generated_dir)
        if not generated_dir.exists():
            return
        
        target_dir = self.run_dir / "generated"
        target_dir.mkdir(exist_ok=True)
        
        for file_path in generated_dir.glob("*"):
            if file_path.is_file():
                shutil.copy2(file_path, target_dir / file_path.name)
        
        print(f"✓ 生成的配置文件已複製到: {target_dir}")
    
    def get_service_log_path(self, service_name: str) -> Path:
        """獲取服務日誌文件路徑。
        
        Args:
            service_name: 服務名稱
            
        Returns:
            日誌文件路徑
        """
        logs_dir = self.run_dir / "logs"
        logs_dir.mkdir(exist_ok=True)
        return logs_dir / f"{service_name}.log"
    
    def save_process_info(self, service_name: str, pid: int) -> None:
        """保存進程信息。
        
        Args:
            service_name: 服務名稱
            pid: 進程 ID
        """
        processes_file = self.run_dir / "processes.json"
        
        # 讀取現有數據
        processes = {}
        if processes_file.exists():
            with open(processes_file, 'r') as f:
                processes = json.load(f)
        
        # 添加新進程
        processes[service_name] = {
            'pid': pid,
            'started_at': datetime.now().isoformat(),
        }
        
        # 保存
        with open(processes_file, 'w') as f:
            json.dump(processes, f, indent=2)
    
    def save_execution_plan(self, plan: Dict[str, Any]) -> None:
        """保存執行計劃。
        
        Args:
            plan: 執行計劃字典
        """
        plan_file = self.run_dir / "execution_plan.json"
        with open(plan_file, 'w', encoding='utf-8') as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)
        
        print(f"✓ 執行計劃已保存: {plan_file}")
    
    def save_summary(self, summary: Dict[str, Any]) -> None:
        """保存執行摘要。
        
        Args:
            summary: 摘要字典
        """
        summary_file = self.run_dir / "summary.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
    
    def get_latest_run(self) -> Optional[Path]:
        """獲取最新的運行目錄。
        
        Returns:
            最新運行目錄的路徑，如果不存在返回 None
        """
        if not self.runs_dir.exists():
            return None
        
        run_dirs = [d for d in self.runs_dir.iterdir() if d.is_dir()]
        if not run_dirs:
            return None
        
        return max(run_dirs, key=lambda d: d.stat().st_mtime)
    
    @classmethod
    def get_run_by_id(cls, base_dir: str, run_id: str) -> Optional['RunState']:
        """根據運行 ID 獲取 RunState。
        
        Args:
            base_dir: 基礎目錄
            run_id: 運行 ID
            
        Returns:
            RunState 實例，如果不存在返回 None
        """
        run_dir = Path(base_dir) / "runs" / run_id
        if not run_dir.exists():
            return None
        
        return cls(base_dir, run_id)
