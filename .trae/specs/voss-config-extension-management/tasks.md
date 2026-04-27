# VOSS 配置规范与扩展管理 - 实施计划

## [x] Task 1: 创建配置模块
- **Priority**: P0
- **Depends On**: None
- **Description**:
  - 创建 `src/voss/config.py` 文件
  - 使用 `pydantic-settings` 定义配置模型：VossSettings、LLMSettings、HaderSettings、ToolSettings、StorageSettings、ExtensionSettings
  - 实现配置读取优先级机制
  - 提供 `load_settings(config_path: str | None = None) -> VossSettings` 函数
  - 无配置时返回当前行为等价默认值
- **Acceptance Criteria Addressed**: AC-1, AC-2, AC-7, AC-8, AC-9, AC-10
- **Test Requirements**:
  - `programmatic` TR-1.1: 配置模型定义正确
  - `programmatic` TR-1.2: 配置读取优先级正确
  - `programmatic` TR-1.3: 无配置时返回默认值
- **Notes**: 确保向后兼容，配置缺失时保持当前行为

## [x] Task 2: 实现配置管理 CLI
- **Priority**: P0
- **Depends On**: Task 1
- **Description**:
  - 在 `src/voss/cli.py` 中添加配置管理命令
  - 实现 `voss config show` 命令，显示合并后的有效配置，隐藏敏感值
  - 实现 `voss config init --path voss.yaml` 命令，生成示例配置，不覆盖已有文件
- **Acceptance Criteria Addressed**: AC-3, AC-4
- **Test Requirements**:
  - `programmatic` TR-2.1: `voss config show` 输出有效配置且不泄露密钥
  - `programmatic` TR-2.2: `voss config init` 不覆盖已有配置
- **Notes**: 确保敏感信息不泄露

## [x] Task 3: 实现扩展管理 CLI
- **Priority**: P0
- **Depends On**: Task 1
- **Description**:
  - 在 `src/voss/cli.py` 中添加扩展管理命令
  - 实现 `voss extensions list` 命令，列出配置中启用/可发现的扩展
  - 实现 `voss extensions enable NAME` 命令，只修改用户配置文件
  - 实现 `voss extensions disable NAME` 命令，只修改用户配置文件
- **Acceptance Criteria Addressed**: AC-5, AC-6
- **Test Requirements**:
  - `programmatic` TR-3.1: `voss extensions list` 在无扩展时稳定输出空列表
  - `programmatic` TR-3.2: 启用/禁用扩展只修改用户配置文件
- **Notes**: 不直接加载不可信代码

## [x] Task 4: 实现扩展注册机制
- **Priority**: P0
- **Depends On**: Task 1
- **Description**:
  - 创建 `src/voss/extensions/` 目录结构
  - 实现扩展注册中心 `ExtensionRegistry`
  - 支持 Python entry point `voss.extensions` 和配置文件 `extensions.search_paths` 两种扩展声明方式
  - 每个扩展需提供 `name`、`version`、`register(registry)`
- **Acceptance Criteria Addressed**: AC-6, AC-11
- **Test Requirements**:
  - `programmatic` TR-4.1: 扩展注册中心正确实现
  - `programmatic` TR-4.2: 未启用扩展不会加载
  - `programmatic` TR-4.3: 扩展工具调用仍通过 ToolExecutionSystem
- **Notes**: 确保扩展安全，不能绕过授权、状态机和工具安全系统

## [x] Task 5: 集成配置到现有模块
- **Priority**: P1
- **Depends On**: Task 1, Task 2, Task 3, Task 4
- **Description**:
  - 将配置集成到 hader 模块
  - 将配置集成到 LLM 适配器
  - 将配置集成到授权存储
  - 将配置集成到工具安全系统
- **Acceptance Criteria Addressed**: AC-7, AC-8, AC-9, AC-10
- **Test Requirements**:
  - `programmatic` TR-5.1: hader 配置正确读取
  - `programmatic` TR-5.2: LLM 配置正确读取
  - `programmatic` TR-5.3: 存储配置正确读取
  - `programmatic` TR-5.4: 工具安全配置正确读取
- **Notes**: 确保向后兼容

## [x] Task 6: 完善测试覆盖
- **Priority**: P1
- **Depends On**: Task 1, Task 2, Task 3, Task 4, Task 5
- **Description**:
  - 编写测试用例，覆盖配置加载、配置管理 CLI、扩展管理 CLI、扩展注册机制等功能
  - 确保现有测试通过
- **Acceptance Criteria Addressed**: AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9, AC-10, AC-11
- **Test Requirements**:
  - `programmatic` TR-6.1: 配置加载测试通过
  - `programmatic` TR-6.2: 配置管理 CLI 测试通过
  - `programmatic` TR-6.3: 扩展管理 CLI 测试通过
  - `programmatic` TR-6.4: 扩展注册机制测试通过
  - `programmatic` TR-6.5: 集成测试通过
  - `programmatic` TR-6.6: 现有测试通过
- **Notes**: 确保测试覆盖所有关键功能

## [x] Task 7: 文档更新
- **Priority**: P2
- **Depends On**: Task 1, Task 2, Task 3, Task 4, Task 5
- **Description**:
  - 更新 README.md 文件，添加配置管理说明
  - 更新 PROJECT_FRAMEWORK.md 文件，添加配置和扩展管理的架构说明
  - 提供配置示例和使用指南
- **Acceptance Criteria Addressed**: AC-3, AC-4, AC-5, AC-6
- **Test Requirements**:
  - `human-judgment` TR-7.1: 文档内容完整准确
  - `human-judgment` TR-7.2: 文档格式清晰易读
- **Notes**: 确保文档与代码同步
