# 工珮 VOSS

工珮 VOSS 是面向授权渗透测试方案生成与交接的 Python CLI 工具，专为安全专业人员设计，确保所有渗透测试操作都有合法授权。

## 项目架构

### 核心组件

- **CLI 接口**：提供用户交互命令，支持授权管理和智能体调用
- **状态机**：管理系统状态流转，支持声明授权和正式文档授权两条路径
- **授权系统**：确保所有渗透测试操作都有合法授权，支持声明授权和正式文档授权
- **智能体**：当前唯一面向用户的智能体是 `hader`，用于生成渗透测试方案

### 目录结构

- `src/voss`：核心 Python 包
  - `core/`：核心功能模块
    - `guard/`：授权检查和保护
    - `llm/`：LLM 集成和适配器
    - `stream/`：流处理
    - `hader_session.py`：hader 持续交互会话
  - `utils/`：工具函数和辅助模块
    - `validators/`：文档验证器
- `data/`：本地运行时授权数据目录，不纳入源码管理
- `tests/`：自动化测试
- `PROJECT_FRAMEWORK.md`：项目框架、扩展点和运行流程说明

## 安装

```powershell
python -m pip install -e ".[dev]"
```

## 使用指南

### 1. 授权管理

#### 声明授权

通过命令行直接声明授权：

```powershell
voss auth-declare --target student.example.edu.cn
```

#### 正式文档授权

通过上传授权文件进行授权：

```powershell
voss auth-document --target student.example.edu.cn --file path/to/authorization.pdf
```

#### 查看授权状态

```powershell
voss status
```

### 2. 智能体使用

启动后直接进入 `hader` 交互模式：

```powershell
voss
```

也可以显式进入 `hader` 交互模式：

```powershell
voss hader --request "请针对 student.example.edu.cn 生成渗透测试方案"
```

`--request` 会作为首轮输入执行，随后继续停留在交互模式。脚本或 CI 场景如需单轮执行，可使用：

```powershell
voss hader --once --request "请针对 student.example.edu.cn 生成渗透测试方案"
```

### 3. 交互模式

交互模式内支持以下命令：

```text
/help     - 显示帮助信息
/status   - 查看当前授权和状态机状态
/clear    - 清空当前会话上下文
/exit     - 退出交互模式
/quit     - 退出交互模式
```

### 4. 配置管理

没有配置文件时，VOSS 会保持默认行为。需要自定义时可生成示例配置：

```powershell
voss config init --path voss.yaml
```

查看合并后的有效配置：

```powershell
voss config show
```

配置优先级从低到高为：内置默认值、项目 `voss.yaml`、用户配置、`VOSS_CONFIG` 指定文件、环境变量、显式配置文件参数。用户配置路径为 Windows `%APPDATA%\voss\config.yaml`，其他系统为 `~/.config/voss/config.yaml`。

示例配置：

```yaml
version: 1
llm:
  model: gpt-4o
  temperature: 0.2
hader:
  max_history_messages: 20
tools:
  confirm_policy: auto
  allowed_roots: []
  whitelist:
  - web_search
  - web_fetch
search:
  provider: serpapi
  engine: google
  hl: zh-cn
  gl: cn
  num: 10
  timeout_seconds: 10
  cache_ttl_seconds: 300
extensions:
  enabled: []
  search_paths: []
```

密钥建议通过环境变量提供，不写入配置文件：

```powershell
$env:VOSS_LLM_API_KEY="..."
$env:VOSS_SEARCH_API_KEY="..."
```

### 5. 扩展管理

```powershell
voss extensions list
voss extensions enable my_extension
voss extensions disable my_extension
```

启用或禁用扩展只会修改用户配置，不会立即执行未知扩展代码。扩展注册的工具不会自动进入白名单，仍需通过工具安全策略授权后才能执行。

## 工作流程

1. **授权阶段**：用户通过声明授权或正式文档授权获得测试权限
2. **准备阶段**：系统验证授权状态，确保测试合法
3. **执行阶段**：智能体生成并执行渗透测试方案
4. **结果阶段**：生成测试报告并完成交接

## 最佳实践

1. **授权管理**：始终使用正式文档授权进行正式测试，确保法律合规
2. **目标明确**：在请求中明确测试目标和范围，避免测试范围过大
3. **结果分析**：仔细分析测试结果，重点关注高危漏洞
4. **上下文控制**：长会话中可使用 `/clear` 清理上下文，避免历史过长影响生成质量
5. **配置安全**：不要把 API Key 写入配置文件，优先使用环境变量
6. **定期更新**：定期更新授权状态，确保测试始终在授权范围内

## 测试

```powershell
python -m pytest -q
```
