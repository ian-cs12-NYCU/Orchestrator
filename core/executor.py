"""Executor: 啟動/停止工具，支援 ip vrf exec 和環境變數注入。"""

import os
import subprocess
import signal
from pathlib import Path
from typing import Any, Dict, List, Optional


class Executor:
    """執行和管理服務進程。"""
    
    def __init__(self, config: Dict[str, Any], run_state: 'RunState'):
        """初始化 Executor。
        
        Args:
            config: 完整的配置字典
            run_state: RunState 實例
        """
        self.config = config
        self.run_state = run_state
        self.processes: Dict[str, subprocess.Popen] = {}
    
    def start_service(
        self,
        service_name: str,
        dry_run: bool = False
    ) -> bool:
        """啟動服務。
        
        Args:
            service_name: 服務名稱
            dry_run: 是否為乾跑模式
            
        Returns:
            是否成功啟動
        """
        services = self.config.get('services', {})
        if service_name not in services:
            print(f"✗ 服務 '{service_name}' 不存在")
            return False
        
        service_config = services[service_name]
        exec_config = service_config.get('exec', {})
        
        if not exec_config:
            print(f"✗ 服務 '{service_name}' 沒有配置 exec")
            return False
        
        # 構建命令
        cmd = self._build_command(service_name, exec_config)
        
        # 構建環境變數
        env = self._build_environment(service_name, exec_config)
        
        print(f"\n啟動服務: {service_name}")
        print(f"  命令: {' '.join(cmd)}")
        if env:
            print(f"  環境變數: {list(env.keys())}")
        
        if dry_run:
            print(f"  [乾跑] 不會實際執行")
            return True
        
        # 打開日誌文件
        log_file = self.run_state.get_service_log_path(service_name)
        
        try:
            with open(log_file, 'w') as log_f:
                process = subprocess.Popen(
                    cmd,
                    env=env,
                    stdout=log_f,
                    stderr=subprocess.STDOUT,
                    cwd=self.config.get('global', {}).get('workdir'),
                )
                
                self.processes[service_name] = process
                print(f"✓ 服務已啟動，PID: {process.pid}")
                print(f"  日誌: {log_file}")
                
                # 保存進程信息
                self.run_state.save_process_info(service_name, process.pid)
                
                return True
        except Exception as e:
            print(f"✗ 啟動服務失敗: {e}")
            return False
    
    def _build_command(self, service_name: str, exec_config: Dict[str, Any]) -> List[str]:
        """構建執行命令。
        
        Args:
            service_name: 服務名稱
            exec_config: exec 配置
            
        Returns:
            命令列表
        """
        cmd = exec_config.get('cmd', [])
        if isinstance(cmd, str):
            cmd = [cmd]
        
        # 如果啟用了 VRF，在命令前加上 ip vrf exec
        use_vrf = exec_config.get('vrf', False)
        if use_vrf:
            vrf_name = self.config.get('global', {}).get('vrf')
            if vrf_name:
                cmd = ['ip', 'vrf', 'exec', vrf_name] + cmd
        
        return cmd
    
    def _build_environment(
        self,
        service_name: str,
        exec_config: Dict[str, Any]
    ) -> Dict[str, str]:
        """構建環境變數。
        
        Args:
            service_name: 服務名稱
            exec_config: exec 配置
            
        Returns:
            環境變數字典
        """
        # 從當前環境開始
        env = dict(os.environ)
        
        # 添加全局環境變數
        global_env = self.config.get('global', {}).get('env', {})
        for key, value in global_env.items():
            env[key] = str(value)
        
        # 添加服務特定的環境變數
        service_env = exec_config.get('env', {})
        for key, value in service_env.items():
            env[key] = str(value)
        
        # 從 env 文件加載環境變數
        env_from_file = exec_config.get('env_from_file')
        if env_from_file:
            env_file_path = Path(env_from_file)
            if env_file_path.exists():
                env.update(self._load_env_file(env_file_path))
            else:
                print(f"  ⚠ 環境變數文件不存在: {env_file_path}")
        
        return env
    
    def _load_env_file(self, env_file: Path) -> Dict[str, str]:
        """從 .env 文件加載環境變數。
        
        Args:
            env_file: .env 文件路徑
            
        Returns:
            環境變數字典
        """
        env = {}
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                
                if '=' in line:
                    key, value = line.split('=', 1)
                    env[key.strip()] = value.strip()
        
        return env
    
    def stop_service(self, service_name: str, timeout: int = 10) -> bool:
        """停止服務。
        
        Args:
            service_name: 服務名稱
            timeout: 等待進程終止的超時時間（秒）
            
        Returns:
            是否成功停止
        """
        if service_name not in self.processes:
            print(f"⚠ 服務 '{service_name}' 未運行")
            return False
        
        process = self.processes[service_name]
        
        print(f"停止服務: {service_name} (PID: {process.pid})")
        
        try:
            # 嘗試優雅地終止
            process.terminate()
            
            try:
                process.wait(timeout=timeout)
                print(f"✓ 服務已停止")
            except subprocess.TimeoutExpired:
                # 強制殺死
                print(f"  超時，強制殺死進程...")
                process.kill()
                process.wait()
                print(f"✓ 服務已強制停止")
            
            del self.processes[service_name]
            return True
        except Exception as e:
            print(f"✗ 停止服務失敗: {e}")
            return False
    
    def stop_all_services(self) -> None:
        """停止所有運行中的服務。"""
        service_names = list(self.processes.keys())
        for service_name in reversed(service_names):
            self.stop_service(service_name)
    
    def get_service_status(self, service_name: str) -> Optional[str]:
        """獲取服務狀態。
        
        Args:
            service_name: 服務名稱
            
        Returns:
            服務狀態字符串
        """
        if service_name not in self.processes:
            return "未運行"
        
        process = self.processes[service_name]
        if process.poll() is None:
            return f"運行中 (PID: {process.pid})"
        else:
            return f"已退出 (退出碼: {process.returncode})"
    
    def get_all_statuses(self) -> Dict[str, str]:
        """獲取所有服務的狀態。
        
        Returns:
            服務名稱到狀態的映射
        """
        services = self.config.get('services', {})
        statuses = {}
        
        for service_name in services.keys():
            statuses[service_name] = self.get_service_status(service_name)
        
        return statuses
