# Orchestrator

一個強大的 CLI 服務編排工具，支援動態配置生成、條件啟動、VRF 網絡隔離等功能。

## 功能特色

- ✨ **動態配置生成**：使用 Jinja2 模板，支援計算字段和環境變數展開
- 🔄 **智能依賴管理**：自動計算服務啟動順序，支援依賴關係
- 🎯 **條件啟動**：多種條件類型（確認、網絡接口、HTTP、TCP 等）
- 🌐 **VRF 支援**：使用 `ip vrf exec` 在指定 VRF 中執行服務
- 📝 **配置驗證**：使用 JSON Schema 驗證配置正確性
- 🔍 **執行追蹤**：每次執行保存完整的日誌和配置快照
- 🧪 **乾跑模式**：測試配置而不實際執行

## 架構設計

### 核心模組

1. **ConfigLoader**：讀取 `parent.yaml`，支援環境變數展開與路徑解析
2. **ValueResolver**：計算動態字段（computed）和模板變數（vars）
3. **TemplateRenderer**：渲染 Jinja2 模板生成子配置文件
4. **Validator**：使用 JSON Schema 驗證配置
5. **ConditionEngine**：評估啟動條件和依賴關係
6. **Executor**：執行服務進程，支援 VRF 和環境變數注入
7. **RunState**：管理執行狀態，保存日誌和快照

### 目錄結構

```
orchestrator/
├── parent.yaml              # 主配置文件
├── templates/               # Jinja2 模板目錄
│   ├── packet_rusher.j2
│   ├── monitor.j2
│   └── locust.env.j2
├── schemas/                 # JSON Schema 驗證文件
│   ├── parent.schema.json
│   ├── packet_rusher.schema.json
│   └── monitor.schema.json
├── plugins/                 # 自訂擴展
│   ├── filters.py          # Jinja2 過濾器
│   └── conditions.py       # 條件檢查函數
├── generated/              # 生成的配置文件
├── runs/                   # 執行記錄
│   └── 20231103_143022/   # 時間戳目錄
│       ├── config_snapshot.json
│       ├── logs/
│       └── generated/
└── orch_cli.py            # CLI 入口
```

## 安裝

### 使用 uv（推薦）

```bash
# 安裝 uv（如果尚未安裝）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 進入專案目錄
cd orchestrator

# 創建虛擬環境並安裝依賴
uv venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 安裝依賴
uv pip install -r requirements.txt

# 或使用 pyproject.toml
uv pip install -e .
```

### 使用 pip

```bash
cd orchestrator
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 快速開始

### 1. 配置 parent.yaml

```yaml
global:
  workdir: /home/vagrant/project
  vrf: vrf0000000001
  env:
    DN_SERVER: 10.201.0.123

services:
  my_service:
    template: my_template
    output: generated/my_service.yaml
    vars:
      port: 8080
    exec:
      cmd: ["/usr/local/bin/my_service", "--config", "{{ services.my_service.output }}"]
      vrf: true
    start_when:
      depends_on: []
      conditions:
        - type: confirm
          message: "啟動服務？"
```

### 2. 創建模板

創建 `templates/my_template.j2`：

```yaml
port: {{ vars.port }}
host: 0.0.0.0
```

### 3. 使用命令

```bash
# 查看執行計劃
python orch_cli.py plan

# 生成配置文件
python orch_cli.py gen

# 驗證配置
python orch_cli.py validate

# 啟動所有服務
python orch_cli.py up

# 查看服務狀態
python orch_cli.py status

# 停止服務
python orch_cli.py stop my_service
```

## CLI 命令參考

### gen - 生成配置文件

```bash
# 生成所有服務的配置
orch gen

# 生成特定服務
orch gen --service packet_rusher

# 打印生成的內容（不寫入文件）
orch gen --print

# 乾跑模式
orch gen --dry-run
```

### plan - 查看執行計劃

```bash
# 顯示完整執行計劃
orch plan

# 只計劃到指定服務
orch plan --until monitor
```

### up - 啟動所有服務

```bash
# 啟動所有服務（互動模式）
orch up

# 自動批准所有確認
orch up --auto-approve

# 只啟動到指定服務
orch up --until locust

# 乾跑模式（不實際執行）
orch up --dry-run
```

### start - 啟動單個服務

```bash
# 啟動服務（互動模式）
orch start packet_rusher

# 自動批准
orch start packet_rusher --auto-approve
```

### stop - 停止服務

```bash
orch stop packet_rusher
```

### status - 查看服務狀態

```bash
orch status
```

### validate - 驗證配置

```bash
# 驗證所有配置
orch validate

# 驗證特定服務
orch validate --service packet_rusher monitor
```

## 計算字段（Computed Fields）

在 `parent.yaml` 中定義可重用的計算值：

```yaml
computed:
  ue_pool:
    fn: ip_range
    args:
      start: 10.60.0.1
      count: 254
  
  monitor_ifaces:
    fn: concat_list
    args:
      items:
        - "{{ services.packet_rusher.vars.ifname }}"
        - n6uplink0
```

### 內建計算函數

- `ip_range(start, count)`：生成 IP 範圍字符串
- `ip_range_list(start, count)`：生成 IP 地址列表
- `rand_port(min, max)`：生成隨機端口
- `concat_list(items)`：合併列表
- `expand_env(s)`：展開環境變數
- `to_yaml(obj)`：序列化為 YAML
- `to_json(obj)`：序列化為 JSON

## 啟動條件（Conditions）

### confirm - 互動確認

```yaml
conditions:
  - type: confirm
    message: "是否啟動服務？"
```

### iface_up - 等待網絡接口啟動

```yaml
conditions:
  - type: iface_up
    ifname: val0000000001
    timeout_sec: 60
```

### file_exists - 檢查文件存在

```yaml
conditions:
  - type: file_exists
    path: /tmp/ready.flag
```

### tcp_listen - 等待 TCP 端口監聽

```yaml
conditions:
  - type: tcp_listen
    host: localhost
    port: 8080
    timeout_sec: 30
```

### http_ready - 等待 HTTP 服務就緒

```yaml
conditions:
  - type: http_ready
    url: http://10.201.0.123
    timeout_sec: 30
    expected_status: 200
```

### delay - 固定延遲

```yaml
conditions:
  - type: delay
    seconds: 5
```

## 環境變數

### 全局環境變數

```yaml
global:
  env:
    DN_SERVER: 10.201.0.123
    LOG_LEVEL: info
```

### 服務特定環境變數

```yaml
services:
  my_service:
    exec:
      env:
        SERVICE_PORT: 8080
```

### 從文件加載環境變數

```yaml
services:
  locust:
    exec:
      env_from_file: "{{ services.locust.output }}"
```

## VRF 支援

在服務配置中啟用 VRF：

```yaml
services:
  my_service:
    exec:
      cmd: ["/usr/local/bin/my_service"]
      vrf: true  # 將使用 ip vrf exec <vrf_name>
```

實際執行的命令會變成：

```bash
ip vrf exec vrf0000000001 /usr/local/bin/my_service
```

## 執行記錄

每次執行會在 `runs/<timestamp>/` 目錄下保存：

- `config_snapshot.json`：配置快照
- `execution_plan.json`：執行計劃
- `processes.json`：進程信息
- `logs/`：服務日誌
- `generated/`：生成的配置文件副本
- `summary.json`：執行摘要

## 開發

### 自訂過濾器

在 `plugins/filters.py` 中添加：

```python
def my_custom_filter(value):
    return value.upper()

# 在 get_custom_filters() 中註冊
def get_custom_filters():
    return {
        # ... 其他過濾器
        'my_custom_filter': my_custom_filter,
    }
```

### 自訂條件

在 `plugins/conditions.py` 中添加：

```python
def _check_my_condition(params: Dict[str, Any], auto_approve: bool) -> bool:
    # 實現您的條件邏輯
    return True

# 在 check_condition() 中註冊
handlers = {
    # ... 其他處理器
    'my_condition': _check_my_condition,
}
```

## 範例場景

### 5G 測試場景

```yaml
services:
  packet_rusher:  # UE 模擬器
    start_when:
      conditions:
        - type: confirm
  
  monitor:  # 網絡監控
    start_when:
      depends_on: [packet_rusher]
      conditions:
        - type: iface_up
          ifname: val0000000001
  
  locust:  # 流量生成
    start_when:
      depends_on: [packet_rusher]
      conditions:
        - type: confirm
        - type: http_ready
          url: http://dn-server
```

## 故障排除

### 虛擬環境問題

```bash
# 確認虛擬環境已激活
which python

# 重新安裝依賴
uv pip install -r requirements.txt --force-reinstall
```

### 權限問題

某些操作（如 `ip vrf exec`）需要 root 權限：

```bash
sudo python orch_cli.py up
```

### 日誌查看

```bash
# 查看最新執行的日誌
ls -ltr runs/
tail -f runs/20231103_143022/logs/packet_rusher.log
```

## 授權

MIT License

## 貢獻

歡迎提交 Issue 和 Pull Request！
