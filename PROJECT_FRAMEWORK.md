# 工珮 VOSS 项目框架

本文档详细介绍工珮 VOSS 项目的架构设计、扩展点和运行流程，为开发者提供完整的技术参考。

## 1. 架构设计

### 1.1 核心架构

工珮 VOSS 采用模块化设计，主要由以下核心组件组成：

```mermaid
flowchart TD
    subgraph 用户层
        CLI[CLI 命令行接口]
        Interactive[交互模式]
    end

    subgraph 核心层
        StateMachine[状态机]
        AuthSystem[授权系统]
        AgentSystem[智能体系统]
    end

    subgraph 工具层
        AuthStore[授权存储]
        DocumentValidator[文档验证器]
        LLMAdapter[LLM 适配器]
    end

    subgraph 数据层
        DataStore[授权数据存储]
    end

    CLI --> StateMachine
    Interactive --> StateMachine
    StateMachine --> AuthSystem
    StateMachine --> AgentSystem
    AuthSystem --> AuthStore
    AuthSystem --> DocumentValidator
    AgentSystem --> LLMAdapter
    AuthStore --> DataStore
```

### 1.2 状态管理

系统使用状态机管理整个工作流程，状态流转如下：

```mermaid
flowchart LR
    UNINITIALIZED[未初始化] --> UNAUTHORIZED[未授权]
    UNAUTHORIZED --> DECLARED_AUTH[声明授权]
    UNAUTHORIZED --> DOCUMENT_AUTH[正式文档授权]
    DECLARED_AUTH --> READY[准备就绪]
    DOCUMENT_AUTH --> READY
    READY --> RUNNING[运行中]
    RUNNING --> COMPLETED[已完成]
    RUNNING --> FAILED[失败]
    COMPLETED --> READY
    FAILED --> READY
```

## 2. 核心模块

### 2.1 CLI 接口

**文件**：`src/voss/cli.py`

提供用户交互命令，支持以下功能：
- `auth-declare`：声明授权
- `auth-document`：正式文档授权
- `hader`：调用 hader 智能体
- `status`：查看授权状态
- `config show/init`：查看或初始化配置
- `extensions list/enable/disable`：管理扩展启用状态

### 2.2 状态机

**文件**：`src/voss/core/state_machine.py`

管理系统状态流转，确保操作按照正确的流程执行。

### 2.3 授权系统

**文件**：`src/voss/utils/authorization.py`

确保所有渗透测试操作都有合法授权，支持两种授权方式：
- 声明授权：用户通过命令行直接声明授权
- 正式文档授权：用户上传授权文件进行验证

### 2.4 智能体系统

**文件**：`src/voss/core/llm/react_adapter.py`

集成 LLM 能力，为用户提供智能渗透测试方案生成服务。

## 3. 扩展点

### 3.1 智能体扩展

系统支持添加新的智能体，扩展步骤：

1. 在 `src/voss/core/llm/` 目录下创建新的智能体适配器
2. 在 `cli.py` 中添加对应的命令
3. 更新状态机以支持新智能体的状态流转

### 3.2 授权方式扩展

系统支持扩展授权方式，扩展步骤：

1. 在 `src/voss/utils/` 目录下创建新的授权验证器
2. 在 `AuthorizationChecker` 中集成新的授权方式
3. 更新状态机以支持新的授权状态

### 3.3 工具系统扩展

**文件**：`src/voss/core/tool_system.py`

系统支持添加新的工具，扩展步骤：

1. 在 `tool_system.py` 中注册新工具
2. 在智能体中集成新工具的调用逻辑

### 3.4 配置与扩展管理

**文件**：`src/voss/config.py`、`src/voss/extensions/registry.py`

配置优先级为：内置默认值 < 项目 `voss.yaml` < 用户配置 < `VOSS_CONFIG` < 环境变量 < 显式配置参数。扩展必须显式启用，且只能通过注册中心声明工具执行器；工具执行仍由 `ToolExecutionSystem` 统一校验白名单、资产范围和路径范围。

## 4. 运行流程

### 4.1 授权流程

1. **声明授权流程**：
   - 用户执行 `voss auth-declare --target <target>`
   - 系统创建授权记录
   - 状态机从 `UNAUTHORIZED` 转换到 `DECLARED_AUTH`
   - 状态机从 `DECLARED_AUTH` 转换到 `READY`

2. **正式文档授权流程**：
   - 用户执行 `voss auth-document --target <target> --file <file>`
   - 系统验证授权文件
   - 系统创建授权记录
   - 状态机从 `UNAUTHORIZED` 转换到 `DOCUMENT_AUTH`
   - 状态机从 `DOCUMENT_AUTH` 转换到 `READY`

### 4.2 智能体运行流程

1. 用户执行 `voss hader --request <request>`
2. 系统检查授权状态
3. 状态机从 `READY` 转换到 `RUNNING`
4. 智能体生成渗透测试方案
5. 状态机从 `RUNNING` 转换到 `COMPLETED`

### 4.3 交互模式流程

1. 用户执行 `voss` 进入交互模式
2. 系统显示欢迎信息和可用命令
3. 用户输入命令，系统执行相应操作
4. 用户输入 `/exit` 退出交互模式

## 5. 数据存储

### 5.1 授权数据

授权数据存储在 `data/authorizations.json` 文件中，包含以下信息：
- 授权 ID
- 目标地址
- 授权类型（声明授权或正式文档授权）
- 授权时间
- 过期时间
- 状态（有效、过期、撤销）
- 文档哈希（仅正式文档授权）

### 5.2 状态数据

状态数据存储在状态机实例中，包含：
- 当前状态
- 状态历史
- 上下文信息

## 6. 安全考虑

1. **授权验证**：所有操作都需要授权验证，确保测试合法
2. **输入验证**：对用户输入进行严格验证，防止注入攻击
3. **错误处理**：对错误进行适当处理，避免敏感信息泄露
4. **数据保护**：授权数据存储在本地，确保数据安全

## 7. 性能优化

1. **缓存机制**：对授权状态进行缓存，减少重复验证
2. **异步处理**：对耗时操作采用异步处理，提高响应速度
3. **批量操作**：对批量任务采用批量处理，提高效率

## 8. 开发指南

### 8.1 环境设置

```powershell
python -m pip install -e ".[dev]"
```

### 8.2 测试

```powershell
python -m pytest -q
```

### 8.3 代码规范

- 遵循 PEP 8 代码规范
- 使用类型注解
- 编写单元测试
- 保持代码模块化和可测试性

## 9. 部署指南

### 9.1 本地部署

1. 克隆代码仓库
2. 安装依赖
3. 运行 `python -m pip install -e .` 安装包
4. 使用 `voss` 命令启动工具

### 9.2 容器部署

可以使用 Docker 容器化部署，示例 Dockerfile：

```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY . .

RUN pip install -e ".[dev]"

CMD ["voss"]
```

## 10. 监控与维护

1. **日志管理**：系统生成操作日志，便于问题排查
2. **状态监控**：定期检查授权状态，确保系统正常运行
3. **更新维护**：定期更新系统，修复漏洞和添加新功能

## 11. 未来规划

1. **多智能体支持**：添加更多专业智能体，支持不同类型的渗透测试
2. **Web 界面**：开发 Web 界面，提供更友好的用户体验
3. **API 接口**：提供 API 接口，支持集成到其他系统
4. **多语言支持**：支持多语言界面和文档
5. **高级分析**：提供更高级的测试结果分析和报告生成功能
