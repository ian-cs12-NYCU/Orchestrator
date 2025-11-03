"""條件檢查引擎，支援多種條件類型。"""

import os
import time
import socket
import requests
from pathlib import Path
from typing import Dict, Any, Optional


def check_condition(
    condition_type: str,
    params: Dict[str, Any],
    auto_approve: bool = False
) -> bool:
    """檢查單個條件是否滿足。
    
    Args:
        condition_type: 條件類型
        params: 條件參數
        auto_approve: 是否自動批准（用於 confirm 類型）
        
    Returns:
        條件是否滿足
    """
    handlers = {
        'confirm': _check_confirm,
        'iface_up': _check_iface_up,
        'file_exists': _check_file_exists,
        'tcp_listen': _check_tcp_listen,
        'http_ready': _check_http_ready,
        'delay': _check_delay,
    }
    
    handler = handlers.get(condition_type)
    if not handler:
        raise ValueError(f"未知的條件類型: {condition_type}")
    
    return handler(params, auto_approve)


def _check_confirm(params: Dict[str, Any], auto_approve: bool) -> bool:
    """確認條件：詢問用戶是否繼續。
    
    Args:
        params: 包含 'message' 鍵的字典
        auto_approve: 是否自動批准
        
    Returns:
        用戶確認或自動批准返回 True
    """
    if auto_approve:
        print(f"[自動批准] {params.get('message', '繼續？')}")
        return True
    
    message = params.get('message', '是否繼續？')
    response = input(f"{message} (y/N): ").strip().lower()
    return response in ['y', 'yes']


def _check_iface_up(params: Dict[str, Any], auto_approve: bool) -> bool:
    """檢查網絡接口是否啟動。
    
    Args:
        params: 包含 'ifname' 和可選 'timeout_sec' 的字典
        auto_approve: 未使用
        
    Returns:
        接口已啟動返回 True
    """
    ifname = params.get('ifname')
    timeout_sec = params.get('timeout_sec', 60)
    
    if not ifname:
        raise ValueError("iface_up 條件缺少 'ifname' 參數")
    
    operstate_path = Path(f"/sys/class/net/{ifname}/operstate")
    start_time = time.time()
    
    print(f"等待網絡接口 '{ifname}' 啟動（超時: {timeout_sec}秒）...")
    
    while time.time() - start_time < timeout_sec:
        if operstate_path.exists():
            try:
                with open(operstate_path, 'r') as f:
                    state = f.read().strip()
                if state == 'up':
                    print(f"✓ 網絡接口 '{ifname}' 已啟動")
                    return True
            except Exception as e:
                print(f"讀取接口狀態失敗: {e}")
        
        time.sleep(1)
    
    print(f"✗ 網絡接口 '{ifname}' 在 {timeout_sec}秒內未啟動")
    return False


def _check_file_exists(params: Dict[str, Any], auto_approve: bool) -> bool:
    """檢查文件是否存在。
    
    Args:
        params: 包含 'path' 的字典
        auto_approve: 未使用
        
    Returns:
        文件存在返回 True
    """
    file_path = params.get('path')
    if not file_path:
        raise ValueError("file_exists 條件缺少 'path' 參數")
    
    exists = Path(file_path).exists()
    if exists:
        print(f"✓ 文件存在: {file_path}")
    else:
        print(f"✗ 文件不存在: {file_path}")
    
    return exists


def _check_tcp_listen(params: Dict[str, Any], auto_approve: bool) -> bool:
    """檢查 TCP 端口是否在監聽。
    
    Args:
        params: 包含 'host', 'port' 和可選 'timeout_sec' 的字典
        auto_approve: 未使用
        
    Returns:
        端口在監聽返回 True
    """
    host = params.get('host', 'localhost')
    port = params.get('port')
    timeout_sec = params.get('timeout_sec', 30)
    
    if not port:
        raise ValueError("tcp_listen 條件缺少 'port' 參數")
    
    start_time = time.time()
    print(f"等待 TCP 端口 {host}:{port} 開始監聽（超時: {timeout_sec}秒）...")
    
    while time.time() - start_time < timeout_sec:
        try:
            with socket.create_connection((host, port), timeout=1):
                print(f"✓ TCP 端口 {host}:{port} 已在監聽")
                return True
        except (socket.error, ConnectionRefusedError, TimeoutError):
            pass
        
        time.sleep(1)
    
    print(f"✗ TCP 端口 {host}:{port} 在 {timeout_sec}秒內未開始監聽")
    return False


def _check_http_ready(params: Dict[str, Any], auto_approve: bool) -> bool:
    """檢查 HTTP 服務是否就緒。
    
    Args:
        params: 包含 'url', 可選 'timeout_sec', 'expected_status', 'expected_text' 的字典
        auto_approve: 未使用
        
    Returns:
        HTTP 服務就緒返回 True
    """
    url = params.get('url')
    timeout_sec = params.get('timeout_sec', 30)
    expected_status = params.get('expected_status', 200)
    expected_text = params.get('expected_text')
    
    if not url:
        raise ValueError("http_ready 條件缺少 'url' 參數")
    
    start_time = time.time()
    print(f"等待 HTTP 服務就緒: {url}（超時: {timeout_sec}秒）...")
    
    while time.time() - start_time < timeout_sec:
        try:
            response = requests.get(url, timeout=5)
            
            # 檢查狀態碼
            if expected_status and response.status_code != expected_status:
                print(f"  狀態碼不匹配: {response.status_code} != {expected_status}")
                time.sleep(2)
                continue
            
            # 檢查響應內容
            if expected_text and expected_text not in response.text:
                print(f"  響應內容不包含預期文本")
                time.sleep(2)
                continue
            
            print(f"✓ HTTP 服務就緒: {url}")
            return True
            
        except requests.RequestException as e:
            # print(f"  請求失敗: {e}")
            pass
        
        time.sleep(2)
    
    print(f"✗ HTTP 服務在 {timeout_sec}秒內未就緒")
    return False


def _check_delay(params: Dict[str, Any], auto_approve: bool) -> bool:
    """延遲指定秒數。
    
    Args:
        params: 包含 'seconds' 的字典
        auto_approve: 未使用
        
    Returns:
        總是返回 True
    """
    seconds = params.get('seconds', 0)
    if seconds > 0:
        print(f"延遲 {seconds} 秒...")
        time.sleep(seconds)
    return True
