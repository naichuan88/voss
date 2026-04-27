# VOSS 配置规范与扩展管理 - 产品需求文档

## Overview
- **Summary**: 为 VOSS 增加一套"默认不影响现有执行"的配置与扩展管理能力，配置文件只用于覆盖模型、hader 会话、授权存储、工具安全和扩展注册；扩展默认禁用，必须显式启用并通过现有授权与工具白名单链路。
- **Purpose**: 提供灵活的配置管理能力，同时保持向后兼容，确保默认配置不影响现有执行流程。
- **Target Users**: 渗透测试人员、安全工程师、需要自定义 VOSS 行为的用户。

## Goals
- 实现配置读取优先级机制：内置默认值 < 项目配置 < 用户配置 < 环境变量 < CLI 参数
- 提供标准化的配置文件格式（voss.yaml）
- 实现配置管理 CLI 命令（`config show`、`config init`）
- 实现扩展管理 CLI 命令（`extensions list`、`extensions enable/disable`）
- 将 hader、LLM、授权存储、工具安全接入配置系统
- 实现安全的扩展管理机制

## Non-Goals (Out of Scope)
- 不引入数据库或远程配置中心
- 不实现插件市场、在线安装或自动更新
- 不修改现有代码路径（配置缺失时保持当前行为）
- 不允许扩展绕过授权、状态机和工具安全系统

## Background & Context
- VOSS 是面向授权渗透测试方案生成与交接的 Python CLI 工具
- 当前没有配置管理系统，所有行为由代码硬编码决定
- 需要一种灵活的配置机制，允许用户自定义行为而不修改代码
- 需要支持扩展机制，允许第三方扩展 VOSS 功能

## Functional Requirements
- **FR-1**: 配置读取优先级实现 - 实现固定优先级：内置默认值 < 项目 voss.yaml < 用户配置 < VOSS_CONFIG 指定文件 < 环境变量 < CLI 参数
- **FR-2**: 标准配置文件格式 - 提供 voss.yaml 配置文件格式，支持 app、storage、hader、llm、tools、extensions 等配置项
- **FR-3**: 配置管理 CLI - 实现 `voss config show` 和 `voss config init` 命令
- **FR-4**: 扩展管理 CLI - 实现 `voss extensions list`、`voss extensions enable` 和 `voss extensions disable` 命令
- **FR-5**: hader 配置接入 - `max_history_messages`、`default_once`、`prompt_style` 从配置读取
- **FR-6**: LLM 配置接入 - `provider`、`model`、`temperature`、`timeout_seconds` 从配置读取
- **FR-7**: 存储配置接入 - 授权存储目录从配置读取
- **FR-8**: 工具安全配置接入 - `confirm_policy`、`allowed_roots`、`whitelist` 从配置读取
- **FR-9**: 扩展注册机制 - 支持 Python entry point 和配置文件两种扩展声明方式

## Non-Functional Requirements
- **NFR-1**: 向后兼容 - 配置缺失时保持当前行为完全不变
- **NFR-2**: 安全性 - 扩展必须显式启用，工具调用必须通过 ToolExecutionSystem
- **NFR-3**: 健壮性 - 配置缺失、字段缺失或扩展缺失都不能阻断 VOSS 启动
- **NFR-4**: 可维护性 - 代码结构清晰，模块化设计

## Constraints
- **Technical**: Python 3.11+, pydantic-settings, PyYAML
- **Business**: 确保授权渗透测试的合规性和安全性
- **Dependencies**: 基于 VOSS 现有依赖

## Assumptions
- 配置能力先使用 YAML + Pydantic，不引入数据库或远程配置中心
- 现阶段只做本地扩展注册管理，不做插件市场、在线安装或自动更新
- 默认配置必须保持当前代码路径可运行
- 环境变量命名使用 `VOSS_` 前缀

## Acceptance Criteria

### AC-1: 配置读取优先级
- **Given**: 同时存在内置默认值、项目配置、用户配置、环境变量、CLI 参数
- **When**: VOSS 启动或读取配置
- **Then**: 优先级为：内置默认值 < 项目配置 < 用户配置 < VOSS_CONFIG 指定文件 < 环境变量 < CLI 参数
- **Verification**: `programmatic`
- **Notes**: 确保高优先级配置能正确覆盖低优先级配置

### AC-2: 配置文件格式
- **Given**: 标准的 voss.yaml 配置文件
- **When**: VOSS 读取配置
- **Then**: 能正确解析所有配置项并应用
- **Verification**: `programmatic`
- **Notes**: 包含 app、storage、hader、llm、tools、extensions 等配置项

### AC-3: 配置管理 CLI
- **Given**: VOSS 已安装
- **When**: 执行 `voss config show`
- **Then**: 显示合并后的有效配置，隐藏敏感值
- **Verification**: `programmatic`
- **Notes**: 确保不泄露密钥信息

### AC-4: 配置初始化 CLI
- **Given**: VOSS 已安装
- **When**: 执行 `voss config init --path voss.yaml`
- **Then**: 生成示例配置文件，不覆盖已有文件
- **Verification**: `programmatic`
- **Notes**: 如果文件已存在则不覆盖

### AC-5: 扩展管理 CLI
- **Given**: VOSS 已安装，存在可用扩展
- **When**: 执行 `voss extensions list`
- **Then**: 列出配置中启用/可发现的扩展
- **Verification**: `programmatic`
- **Notes**: 无扩展时输出空列表

### AC-6: 扩展启用/禁用
- **Given**: VOSS 已安装，存在可用扩展
- **When**: 执行 `voss extensions enable/disable NAME`
- **Then**: 只修改用户配置文件，不直接加载不可信代码
- **Verification**: `programmatic`
- **Notes**: 确保安全性，不直接加载未验证的代码

### AC-7: hader 配置接入
- **Given**: 存在 hader 配置
- **When**: 创建 HaderInteractiveSession
- **Then**: max_history_messages 从配置读取，默认仍为 20
- **Verification**: `programmatic`
- **Notes**: 保持向后兼容

### AC-8: LLM 配置接入
- **Given**: 存在 LLM 配置
- **When**: 创建 VossReActAdapter
- **Then**: provider、model、temperature、timeout_seconds 从配置读取
- **Verification**: `programmatic`
- **Notes**: 未配置时使用当前 gpt-4o 默认

### AC-9: 存储配置接入
- **Given**: 存在存储配置
- **When**: 授权存储操作
- **Then**: 授权存储目录从配置读取
- **Verification**: `programmatic`
- **Notes**: 未配置时使用 data/authorizations.json

### AC-10: 工具安全配置接入
- **Given**: 存在工具安全配置
- **When**: 工具执行
- **Then**: confirm_policy、allowed_roots、whitelist 从配置读取
- **Verification**: `programmatic`
- **Notes**: 安全默认值：白名单为空、allowed_roots 为空

### AC-11: 扩展安全
- **Given**: 已启用扩展
- **When**: 扩展尝试注册工具
- **Then**: 工具调用仍通过 ToolExecutionSystem.execute_tool()
- **Verification**: `programmatic`
- **Notes**: 扩展不能绕过授权、状态机和工具安全系统

## Open Questions
- [ ] 配置文件的加密存储如何处理敏感信息？
- [ ] 扩展的签名验证机制如何实现？
- [ ] 配置变更的热重载机制如何实现？