# VOSS hader 交互模式改造 - 实施计划

## [ ] Task 1: 创建 HaderInteractiveSession 模块
- **Priority**: P0
- **Depends On**: None
- **Description**:
  - 创建 `src/voss/core/hader_session.py` 文件
  - 实现 `HaderInteractiveSession` 类，包含 `run`、`run_once` 和 `handle_command` 方法
  - 实现会话历史管理，限制默认上下文窗口为最近 20 条消息
  - 实现内置命令处理（`/help`、`/status`、`/clear`、`/exit`、`/quit`）
- **Acceptance Criteria Addressed**: AC-2, AC-3, AC-4
- **Test Requirements**:
  - `programmatic` TR-1.1: `HaderInteractiveSession` 类正确实现
  - `programmatic` TR-1.2: 会话历史管理功能正常
  - `programmatic` TR-1.3: 内置命令处理功能正常
- **Notes**: 确保代码结构清晰，模块化设计

## [ ] Task 2: 改造 CLI 入口
- **Priority**: P0
- **Depends On**: Task 1
- **Description**:
  - 修改 `src/voss/cli.py` 文件
  - 将 `app = typer.Typer(no_args_is_help=True)` 改为启动回调
  - 实现 `voss` 无子命令时进入 hader 交互模式
  - 实现 `voss hader --request "..."` 先处理请求，然后进入交互模式
  - 实现 `voss hader --once --request "..."` 作为单轮兼容路径
- **Acceptance Criteria Addressed**: AC-1, AC-6
- **Test Requirements**:
  - `programmatic` TR-2.1: `voss` 无子命令时进入交互模式
  - `programmatic` TR-2.2: `voss hader --request "..."` 处理首轮输入后进入交互模式
  - `programmatic` TR-2.3: `voss hader --once --request "..."` 执行单轮请求后退出
- **Notes**: 保持现有命令和参数不变，确保向后兼容

## [ ] Task 3: 实现授权与状态管理
- **Priority**: P0
- **Depends On**: Task 1
- **Description**:
  - 在 `HaderInteractiveSession` 中集成授权校验
  - 每轮对话前调用现有授权校验
  - 启动交互会话时同步授权状态到 VOSS 状态机
  - 运行中状态为 `RUNNING`，正常结束回到 `READY`
- **Acceptance Criteria Addressed**: AC-5
- **Test Requirements**:
  - `programmatic` TR-3.1: 每轮对话前正确调用授权校验
  - `programmatic` TR-3.2: 未授权时显示授权提示并拒绝进入模型调用
  - `programmatic` TR-3.3: 授权状态正确同步到 VOSS 状态机
- **Notes**: 保持现有授权体系不变

## [ ] Task 4: 实现流式显示
- **Priority**: P1
- **Depends On**: Task 1
- **Description**:
  - 在 `HaderInteractiveSession` 中集成 `StreamProcessor`
  - 实现流式输出，保持 Rich 面板风格
  - 确保启动横幅、输入提示、状态提示和退出提示均使用“工珮 VOSS”统一视觉
- **Acceptance Criteria Addressed**: AC-7
- **Test Requirements**:
  - `programmatic` TR-4.1: 流式输出功能正常
  - `programmatic` TR-4.2: 视觉风格统一
- **Notes**: 确保用户体验流畅

## [ ] Task 5: 完善测试覆盖
- **Priority**: P1
- **Depends On**: Task 1, Task 2, Task 3, Task 4
- **Description**:
  - 编写测试用例，覆盖 CLI 行为、交互会话、内置命令、会话历史管理等功能
  - 使用 monkeypatch 模拟 `Prompt.ask` 输入
  - 使用 FakeLLM 验证 LLM 调用
  - 确保现有测试通过
- **Acceptance Criteria Addressed**: AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7
- **Test Requirements**:
  - `programmatic` TR-5.1: CLI 行为测试通过
  - `programmatic` TR-5.2: 交互会话测试通过
  - `programmatic` TR-5.3: 内置命令测试通过
  - `programmatic` TR-5.4: 会话历史管理测试通过
  - `programmatic` TR-5.5: 授权与状态管理测试通过
  - `programmatic` TR-5.6: 单轮模式测试通过
  - `programmatic` TR-5.7: 流式显示测试通过
  - `programmatic` TR-5.8: 现有测试通过
- **Notes**: 确保测试覆盖所有关键功能

## [ ] Task 6: 文档更新
- **Priority**: P2
- **Depends On**: Task 1, Task 2, Task 3, Task 4
- **Description**:
  - 更新 README.md 文件，添加交互模式使用说明
  - 更新 PROJECT_FRAMEWORK.md 文件，添加交互模式的架构说明
  - 提供使用示例和最佳实践
- **Acceptance Criteria Addressed**: AC-1, AC-2, AC-3, AC-4, AC-6
- **Test Requirements**:
  - `human-judgment` TR-6.1: 文档内容完整准确
  - `human-judgment` TR-6.2: 文档格式清晰易读
- **Notes**: 确保文档与代码同步