"""自訂 Jinja2 過濾器與計算函數。"""

import os
import re
import json
import yaml
import random
import ipaddress
from typing import Any, Dict, List, Union


def ip_range(start: str, count: int) -> str:
    """生成 IP 地址範圍字符串。
    
    Args:
        start: 起始 IP 地址
        count: IP 地址數量
        
    Returns:
        IP 範圍字符串，格式如 "10.60.0.1-10.60.0.254"
    """
    try:
        start_ip = ipaddress.IPv4Address(start)
        end_ip = start_ip + count - 1
        return f"{start_ip}-{end_ip}"
    except Exception as e:
        raise ValueError(f"無效的 IP 範圍參數: start={start}, count={count}, 錯誤: {e}")


def ip_range_list(start: str, count: int) -> List[str]:
    """生成 IP 地址列表。
    
    Args:
        start: 起始 IP 地址
        count: IP 地址數量
        
    Returns:
        IP 地址列表
    """
    try:
        start_ip = ipaddress.IPv4Address(start)
        return [str(start_ip + i) for i in range(count)]
    except Exception as e:
        raise ValueError(f"無效的 IP 範圍參數: start={start}, count={count}, 錯誤: {e}")


def rand_port(min_port: int = 10000, max_port: int = 65535) -> int:
    """生成隨機端口號。
    
    Args:
        min_port: 最小端口號
        max_port: 最大端口號
        
    Returns:
        隨機端口號
    """
    return random.randint(min_port, max_port)


def concat_list(items: Union[List, Dict]) -> List:
    """合併列表。
    
    Args:
        items: 可以是列表（直接返回）或包含 'items' 鍵的字典
        
    Returns:
        合併後的列表
    """
    if isinstance(items, list):
        return items
    elif isinstance(items, dict) and 'items' in items:
        result = []
        for item in items['items']:
            if isinstance(item, list):
                result.extend(item)
            else:
                result.append(item)
        return result
    else:
        return []


def expand_env(s: str) -> str:
    """展開字符串中的環境變數 ${VAR}。
    
    Args:
        s: 要處理的字符串
        
    Returns:
        展開環境變數後的字符串
    """
    def replace_var(match):
        var_name = match.group(1)
        default_value = match.group(2) if match.group(2) else ""
        return os.environ.get(var_name, default_value)
    
    # 處理 ${VAR:-default}
    s = re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*):?-?([^}]*)\}', replace_var, s)
    # 處理 $VAR
    s = re.sub(r'\$([A-Za-z_][A-Za-z0-9_]*)', lambda m: os.environ.get(m.group(1), ''), s)
    
    return s


def to_yaml(obj: Any) -> str:
    """將對象序列化為 YAML 字符串。
    
    Args:
        obj: 要序列化的對象
        
    Returns:
        YAML 字符串
    """
    return yaml.dump(obj, default_flow_style=False, allow_unicode=True)


def to_json(obj: Any, indent: int = 2) -> str:
    """將對象序列化為 JSON 字符串。
    
    Args:
        obj: 要序列化的對象
        indent: 縮進空格數
        
    Returns:
        JSON 字符串
    """
    return json.dumps(obj, indent=indent, ensure_ascii=False)


def from_yaml(s: str) -> Any:
    """從 YAML 字符串解析對象。
    
    Args:
        s: YAML 字符串
        
    Returns:
        解析後的對象
    """
    return yaml.safe_load(s)


def from_json(s: str) -> Any:
    """從 JSON 字符串解析對象。
    
    Args:
        s: JSON 字符串
        
    Returns:
        解析後的對象
    """
    return json.loads(s)


def calculate_locust_users(
    benign_user: int,
    attacker: int,
    user_weights: List[int]
) -> Dict[str, Any]:
    """根據 benign_user（PacketRusher interface 數量）和 weight 計算各類用戶數量。
    
    權重代表每個 user class 相對於 benign_user 的倍數關係。
    例如：benign_user=30, weights=[1,2,1] 代表：
    - social 使用 1 倍 = 30 * (1/2) = 15 users
    - video 使用 2 倍 = 30 * (2/2) = 30 users  
    - dns 使用 1 倍 = 30 * (1/2) = 15 users
    - total = 15 + 30 + 15 = 60 users
    
    Args:
        benign_user: PacketRusher interface 數量（基準值）
        attacker: 攻擊者數量
        user_weights: 用戶類型的權重列表 [social, video, dns]
        
    Returns:
        包含各類用戶數量的字典
    """
    # 找到最大權重作為基準
    max_weight = max(user_weights)
    
    # 計算各類用戶數量（相對於最大權重）
    # benign_user 對應最大權重，其他按比例縮放
    social_users = int(benign_user * user_weights[0] / max_weight)
    video_users = int(benign_user * user_weights[1] / max_weight)
    dns_users = int(benign_user * user_weights[2] / max_weight)
    
    # 總 locust users = 所有 user class 的總和
    total_benign_users = social_users + video_users + dns_users
    total_users = total_benign_users + attacker
    
    return {
        'social_users': social_users,
        'video_users': video_users,
        'dns_users': dns_users,
        'attacker': attacker,
        'total_users': total_users,
        'benign_users': total_benign_users
    }


def calculate_spawn_rate(total_users: int, spawn_rate_per_sec: int) -> int:
    """計算 Locust spawn-rate（每秒生成用戶數）。
    
    Args:
        total_users: 總用戶數
        spawn_rate_per_sec: 期望每秒生成的用戶數
        
    Returns:
        spawn-rate 值
    """
    return spawn_rate_per_sec


def get_custom_filters() -> Dict[str, Any]:
    """獲取所有自訂過濾器的字典。
    
    Returns:
        過濾器名稱到函數的映射
    """
    return {
        'ip_range': ip_range,
        'ip_range_list': ip_range_list,
        'rand_port': rand_port,
        'concat_list': concat_list,
        'expand_env': expand_env,
        'to_yaml': to_yaml,
        'to_json': to_json,
        'from_yaml': from_yaml,
        'from_json': from_json,
        'calculate_locust_users': calculate_locust_users,
        'calculate_spawn_rate': calculate_spawn_rate,
    }
