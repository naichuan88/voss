# VOSS hader 交互模式改造 - 产品需求文档

## Overview
- **Summary**: 将 VOSS 从“执行 `hader` 后单次响应”改为“启动后进入可持续对话的 hader 交互会话”，保持现有授权体系和品牌不变，新增交互循环、会话历史、流式显示和退出命令。
- **Purpose**: 提升用户体验，支持可持续对话，使 VOSS 成为更实用的渗透测试方案生成工具。
- **Target Users**: 渗透测试人员、安全工程师、授权渗透测试方案生成与交接的使用者。

## Goals
- 将 `voss` 命令默认行为调整为进入 hader 交互模式
- 实现可持续对话的交互会话，支持多轮对话
- 维护会话历史，限制默认上下文窗口
- 提供内置命令（`/help`、`/status`、`/clear`、`/exit`、`/quit`）
- 保持现有授权体系和安全控制不变
- 保留单轮模式作为兼容路径

## Non-Goals (Out of Scope)
- 引入 TUI、WebSocket、SSE 等复杂技术
- 实现持久化会话数据库
- 修改现有授权体系
- 更改包名、CLI 主命令和品牌
- 新增外部依赖

## Background & Context
- VOSS 是面向授权渗透测试方案生成与交接的 Python CLI 工具
- 当前 `hader` 智能体执行后立即退出，不支持可持续对话
- 改造后将提升用户体验，支持多轮交互，更符合 LLM 交互的使用习惯
- 保持现有授权体系和安全控制，确保工具执行安全

## Functional Requirements
- **FR-1**: CLI 入口改造 - 将 `voss` 无子命令执行时进入 hader 交互模式
- **FR-2**: 交互会话实现 - 新增 `HaderInteractiveSession` 类，支持可持续对话
- **FR-3**: 内置命令支持 - 实现 `/help`、`/status`、`/clear`、`/exit`、`/quit` 命令
- **FR-4**: 会话历史管理 - 维护内存历史，限制默认上下文窗口为最近 20 条消息
- **FR-5**: 授权与状态管理 - 每轮对话前调用授权校验，同步授权状态到 VOSS 状态机
- **FR-6**: 单轮模式保留 - 新增 `--once` 选项，作为脚本/CI 的一次性兼容路径
- **FR-7**: 流式显示 - 使用 `StreamProcessor` 实现流式输出

## Non-Functional Requirements
- **NFR-1**: 安全性 - 保持现有授权体系和工具执行安全控制
- **NFR-2**: 兼容性 - 保留现有命令和参数，确保向后兼容
- **NFR-3**: 用户体验 - 提供流畅的交互体验，支持流式输出
- **NFR-4**: 可维护性 - 代码结构清晰，模块化设计
- **NFR-5**: 性能 - 会话历史管理高效，避免内存占用过大

## Constraints
- **Technical**: Python 3.11+, 保持现有依赖版本
- **Business**: 确保授权渗透测试的合规性和安全性
- **Dependencies**: 基于 VOSS 现有依赖，不新增外部依赖

## Assumptions
- “项目启动后进入交互模式”按 `voss` 无子命令直接进入 hader 对话理解
- 为避免破坏自动化脚本，保留 `--once` 单轮模式
- 本次不引入 TUI、WebSocket、SSE 或持久化会话数据库；会话历史先保存在进程内存
- MCP 暂不需要新增依赖

## Acceptance Criteria

### AC-1: CLI 入口改造
- **Given**: 用户执行 `voss` 命令
- **When**: 无子命令执行
- **Then**: 系统进入 hader 交互模式
- **Verification**: `programmatic`
- **Notes**: 保持 `voss --help` 显示命令帮助

### AC-2: 交互会话实现
- **Given**: 用户进入 hader 交互模式
- **When**: 用户输入问题
- **Then**: 系统生成响应并继续等待下一轮输入
- **Verification**: `programmatic`
- **Notes**: 支持多轮对话，维护会话历史

### AC-3: 内置命令支持
- **Given**: 用户在交互模式中输入内置命令
- **When**: 用户输入 `/help`、`/status`、`/clear`、`/exit`、`/quit`
- **Then**: 系统执行相应命令并显示结果
- **Verification**: `programmatic`
- **Notes**: 内置命令应即时响应，不触发 LLM 调用

### AC-4: 会话历史管理
- **Given**: 用户进行多轮对话
- **When**: 对话轮数超过 20
- **Then**: 系统只保留最近 20 条消息
- **Verification**: `programmatic`
- **Notes**: `/clear` 命令应清空会话历史

### AC-5: 授权与状态管理
- **Given**: 用户进入交互模式
- **When**: 用户输入问题
- **Then**: 系统先检查授权状态，未授权时显示授权提示
- **Verification**: `programmatic`
- **Notes**: 授权状态应同步到 VOSS 状态机

### AC-6: 单轮模式保留
- **Given**: 用户执行 `voss hader --once --request "test"`
- **When**: 命令执行完成
- **Then**: 系统执行单轮请求后退出
- **Verification**: `programmatic`
- **Notes**: 保持与现有脚本的兼容性

### AC-7: 流式显示
- **Given**: 用户在交互模式中输入问题
- **When**: 系统生成响应
- **Then**: 系统使用 `StreamProcessor` 实现流式输出
- **Verification**: `programmatic`
- **Notes**: 保持 Rich 面板风格的统一视觉

## Open Questions
- [ ] 会话历史的具体存储结构如何设计？
- [ ] 流式输出的具体实现细节如何处理？
- [ ] 授权状态检查的时机和频率如何确定？