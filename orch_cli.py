#!/usr/bin/env python3
"""Orchestrator CLI - 服務編排命令行工具"""

import sys
import argparse
from pathlib import Path

from core.config_loader import ConfigLoader
from core.value_resolver import ValueResolver
from core.template_renderer import TemplateRenderer
from core.validator import Validator
from core.condition_engine import ConditionEngine
from core.executor import Executor
from core.run_state import RunState


class OrchestratorCLI:
    """Orchestrator 命令行界面。"""
    
    def __init__(self, config_path: str = "parent.yaml"):
        """初始化 CLI。
        
        Args:
            config_path: 配置文件路徑
        """
        self.config_path = Path(config_path)
        self.base_dir = self.config_path.parent
        
        # 初始化組件
        self.loader = ConfigLoader(str(self.config_path))
        self.config = None
        self.resolver = None
        self.renderer = None
        self.validator = None
        self.condition_engine = None
        self.executor = None
        self.run_state = None
    
    def load_config(self) -> None:
        """加載並解析配置。"""
        print("加載配置文件...")
        self.config = self.loader.load()
        
        print("解析動態值...")
        self.resolver = ValueResolver(self.config)
        self.config = self.resolver.resolve()
        
        # 初始化其他組件
        template_dir = self.base_dir / "templates"
        self.renderer = TemplateRenderer(str(template_dir))
        
        schema_dir = self.base_dir / "schemas"
        self.validator = Validator(str(schema_dir))
        
        self.condition_engine = ConditionEngine(self.config)
    
    def cmd_gen(self, args) -> int:
        """生成配置文件。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        # 確定要生成的服務
        service_names = None
        if args.service and args.service != 'all':
            service_names = [args.service]
        
        # 生成配置
        print("\n生成配置文件...")
        rendered = self.renderer.render_all_services(
            self.config,
            service_names,
            args.dry_run
        )
        
        # 打印內容（如果需要）
        if args.print:
            print("\n" + "=" * 60)
            for service_name, content in rendered.items():
                print(f"\n### {service_name} ###\n")
                print(content)
                print("\n" + "-" * 60)
        
        print(f"\n✓ 成功生成 {len(rendered)} 個配置文件")
        return 0
    
    def cmd_plan(self, args) -> int:
        """顯示執行計劃。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        # 獲取服務啟動順序
        service_order = self.condition_engine.get_service_order(args.until)
        
        print("\n執行計劃:")
        print("=" * 60)
        
        for i, service_name in enumerate(service_order, 1):
            service_config = self.config['services'][service_name]
            exec_config = service_config.get('exec', {})
            start_when = service_config.get('start_when', {})
            
            print(f"\n{i}. 服務: {service_name}")
            
            # 顯示依賴
            depends_on = start_when.get('depends_on', [])
            if depends_on:
                print(f"   依賴: {', '.join(depends_on)}")
            
            # 顯示條件
            conditions = start_when.get('conditions', [])
            if conditions:
                print(f"   條件:")
                for cond in conditions:
                    cond_type = cond.get('type', 'unknown')
                    print(f"     - {cond_type}: {cond}")
            
            # 顯示命令
            cmd = exec_config.get('cmd', [])
            if exec_config.get('vrf'):
                vrf = self.config.get('global', {}).get('vrf', 'N/A')
                print(f"   VRF: {vrf}")
            print(f"   命令: {' '.join(cmd) if isinstance(cmd, list) else cmd}")
        
        print("\n" + "=" * 60)
        print(f"總共 {len(service_order)} 個服務")
        
        return 0
    
    def cmd_up(self, args) -> int:
        """啟動所有服務。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        # 創建運行狀態
        self.run_state = RunState(str(self.base_dir))
        self.run_state.save_config_snapshot(self.config)
        
        # 生成配置文件
        print("\n生成配置文件...")
        self.renderer.render_all_services(self.config, dry_run=args.dry_run)
        
        if not args.dry_run:
            generated_dir = self.base_dir / "generated"
            self.run_state.save_generated_files(str(generated_dir))
        
        # 初始化執行器
        self.executor = Executor(self.config, self.run_state)
        
        # 獲取服務啟動順序
        service_order = self.condition_engine.get_service_order(args.until)
        
        # 保存執行計劃
        plan = {
            'service_order': service_order,
            'auto_approve': args.auto_approve,
            'dry_run': args.dry_run,
        }
        self.run_state.save_execution_plan(plan)
        
        # 依次啟動服務
        started_services = set()
        
        print("\n開始啟動服務...")
        print("=" * 60)
        
        for service_name in service_order:
            print(f"\n準備啟動服務: {service_name}")
            
            # 檢查是否可以啟動
            if not self.condition_engine.can_start_service(
                service_name,
                started_services,
                args.auto_approve
            ):
                print(f"✗ 無法啟動服務 '{service_name}'，停止執行")
                break
            
            # 啟動服務
            if self.executor.start_service(service_name, args.dry_run):
                started_services.add(service_name)
            else:
                print(f"✗ 啟動服務 '{service_name}' 失敗，停止執行")
                break
        
        print("\n" + "=" * 60)
        print(f"成功啟動 {len(started_services)}/{len(service_order)} 個服務")
        
        # 保存摘要
        summary = {
            'started_services': list(started_services),
            'total_services': len(service_order),
        }
        self.run_state.save_summary(summary)
        
        return 0 if len(started_services) == len(service_order) else 1
    
    def cmd_start(self, args) -> int:
        """啟動單個服務。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        # 創建運行狀態
        self.run_state = RunState(str(self.base_dir))
        self.executor = Executor(self.config, self.run_state)
        
        # 檢查條件
        if not self.condition_engine.check_service_conditions(
            args.service,
            args.auto_approve
        ):
            print(f"✗ 服務 '{args.service}' 的啟動條件不滿足")
            return 1
        
        # 啟動服務
        if self.executor.start_service(args.service):
            return 0
        else:
            return 1
    
    def cmd_stop(self, args) -> int:
        """停止服務。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        # 獲取最新的運行狀態
        latest_run = RunState.get_run_by_id(str(self.base_dir), "latest")
        if not latest_run:
            latest_run = RunState(str(self.base_dir))
        
        self.executor = Executor(self.config, latest_run)
        
        if self.executor.stop_service(args.service):
            return 0
        else:
            return 1
    
    def cmd_status(self, args) -> int:
        """顯示服務狀態。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        # 獲取最新的運行狀態
        latest_run = RunState(str(self.base_dir))
        self.executor = Executor(self.config, latest_run)
        
        statuses = self.executor.get_all_statuses()
        
        print("\n服務狀態:")
        print("=" * 60)
        for service_name, status in statuses.items():
            print(f"{service_name:20s} : {status}")
        print("=" * 60)
        
        return 0
    
    def cmd_validate(self, args) -> int:
        """驗證配置文件。
        
        Args:
            args: 命令行參數
            
        Returns:
            退出碼
        """
        self.load_config()
        
        print("\n驗證配置文件...")
        print("=" * 60)
        
        # 驗證 parent 配置
        print("\n驗證 parent.yaml...")
        is_valid, error = self.validator.validate_parent(self.config)
        if is_valid:
            print("✓ parent.yaml 驗證通過")
        else:
            print(f"✗ parent.yaml 驗證失敗: {error}")
            return 1
        
        # 驗證服務配置
        service_names = None
        if args.service:
            service_names = args.service if isinstance(args.service, list) else [args.service]
        
        results = self.validator.validate_all_services(self.config, service_names)
        
        print("\n驗證服務配置:")
        all_valid = True
        for service_name, (is_valid, error) in results.items():
            if is_valid:
                print(f"  ✓ {service_name}")
            else:
                print(f"  ✗ {service_name}: {error}")
                all_valid = False
        
        print("=" * 60)
        
        return 0 if all_valid else 1


def main():
    """CLI 入口點。"""
    parser = argparse.ArgumentParser(
        description="Orchestrator - 服務編排工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    
    parser.add_argument(
        '-c', '--config',
        default='parent.yaml',
        help='配置文件路徑（默認: parent.yaml）'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='命令')
    
    # gen 命令
    parser_gen = subparsers.add_parser('gen', help='生成配置文件')
    parser_gen.add_argument(
        '--service',
        default='all',
        help='服務名稱（默認: all）'
    )
    parser_gen.add_argument(
        '--print',
        action='store_true',
        help='打印生成的內容'
    )
    parser_gen.add_argument(
        '--dry-run',
        action='store_true',
        help='乾跑模式（不實際寫入文件）'
    )
    
    # plan 命令
    parser_plan = subparsers.add_parser('plan', help='顯示執行計劃')
    parser_plan.add_argument(
        '--until',
        help='只計劃到指定服務為止'
    )
    
    # up 命令
    parser_up = subparsers.add_parser('up', help='啟動所有服務')
    parser_up.add_argument(
        '--auto-approve',
        action='store_true',
        help='自動批准所有確認'
    )
    parser_up.add_argument(
        '--until',
        help='只啟動到指定服務為止'
    )
    parser_up.add_argument(
        '--dry-run',
        action='store_true',
        help='乾跑模式（不實際執行）'
    )
    
    # start 命令
    parser_start = subparsers.add_parser('start', help='啟動單個服務')
    parser_start.add_argument('service', help='服務名稱')
    parser_start.add_argument(
        '--auto-approve',
        action='store_true',
        help='自動批准所有確認'
    )
    
    # stop 命令
    parser_stop = subparsers.add_parser('stop', help='停止服務')
    parser_stop.add_argument('service', help='服務名稱')
    
    # status 命令
    parser_status = subparsers.add_parser('status', help='顯示服務狀態')
    
    # validate 命令
    parser_validate = subparsers.add_parser('validate', help='驗證配置文件')
    parser_validate.add_argument(
        '--service',
        nargs='*',
        help='服務名稱（可多個）'
    )
    
    # 解析參數
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # 執行命令
    cli = OrchestratorCLI(args.config)
    
    try:
        if args.command == 'gen':
            return cli.cmd_gen(args)
        elif args.command == 'plan':
            return cli.cmd_plan(args)
        elif args.command == 'up':
            return cli.cmd_up(args)
        elif args.command == 'start':
            return cli.cmd_start(args)
        elif args.command == 'stop':
            return cli.cmd_stop(args)
        elif args.command == 'status':
            return cli.cmd_status(args)
        elif args.command == 'validate':
            return cli.cmd_validate(args)
        else:
            parser.print_help()
            return 1
    except Exception as e:
        print(f"\n✗ 錯誤: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
