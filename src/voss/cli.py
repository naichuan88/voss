import typer
import yaml
from pathlib import Path
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from voss.config import (
    get_settings,
    get_user_config_path,
    init_config,
    load_settings,
    safe_dump_settings,
    set_extension_enabled,
)
from voss.core.hader_session import HaderInteractiveSession
from voss.core.llm.react_adapter import VossReActAdapter
from voss.core.models import AuthorizationDocument
from voss.core.state_machine import VossStateMachine, VossState
from voss.core.tool_system import tool_execution_system
from voss.core.web_tools import get_builtin_web_tools
from voss.extensions import discover_extensions
from voss.utils.authorization import AuthorizationChecker

settings = get_settings()
BRAND_NAME = settings.app.brand_name
APP_HELP = f"{BRAND_NAME} - 面向授权渗透测试方案生成与交接的 Python CLI 工具"

app = typer.Typer(help=APP_HELP, invoke_without_command=True)
config_app = typer.Typer(help="配置管理")
extensions_app = typer.Typer(help="扩展管理")
console = Console(soft_wrap=True)

tool_execution_system.apply_config(
    confirm_policy=settings.tools.confirm_policy,
    allowed_roots=settings.tools.allowed_roots,
    whitelist=settings.tools.whitelist,
)

# 全局状态机和授权检查器
state_machine = VossStateMachine()
auth_checker = AuthorizationChecker()


def _ensure_base_state() -> None:
    """Ensure the in-memory state machine starts from a usable baseline."""
    if state_machine.current_state == VossState.UNINITIALIZED:
        state_machine.transition(VossState.UNAUTHORIZED)


def _sync_state_from_authorization() -> AuthorizationDocument | None:
    """Sync process-local state with the persisted authorization record."""
    _ensure_base_state()
    document = auth_checker.get_current_auth()
    if document is None:
        return None

    if state_machine.current_state == VossState.UNAUTHORIZED:
        if document.is_declared:
            state_machine.transition(VossState.DECLARED_AUTH, target=document.target)
        else:
            state_machine.transition(
                VossState.DOCUMENT_AUTH,
                target=document.target,
                document_path=document.document_path,
            )
        state_machine.transition(VossState.READY)

    return document


def _header(title: str, subtitle: str | None = None) -> None:
    body = f"[bold green]{BRAND_NAME}[/bold green]\n[white]{title}[/white]"
    if subtitle:
        body += f"\n[dim]{subtitle}[/dim]"
    console.print(Panel.fit(body, border_style="green"))


def _auth_table(document: AuthorizationDocument) -> Table:
    table = Table(box=box.SIMPLE_HEAVY, show_header=False)
    table.add_column("Field", style="cyan", no_wrap=True)
    table.add_column("Value", style="white")
    table.add_row("授权ID", document.auth_id)
    table.add_row("目标", document.target)
    table.add_row("类型", "声明授权" if document.is_declared else "正式文档授权")
    table.add_row("授权时间", document.authorized_at.strftime("%Y-%m-%d %H:%M:%S"))
    table.add_row("到期时间", document.expires_at.strftime("%Y-%m-%d %H:%M:%S"))
    table.add_row("剩余天数", f"{document.days_remaining} 天")
    table.add_row("状态", document.status.value)
    if document.document_hash:
        table.add_row("文件哈希", document.document_hash)
    return table


def _create_hader_session() -> HaderInteractiveSession:
    active_settings = get_settings()
    return HaderInteractiveSession(
        adapter=VossReActAdapter(session_id="hader_cli", tools=get_builtin_web_tools()),
        auth_checker=auth_checker,
        state_machine=state_machine,
        console=console,
        brand_name=active_settings.app.brand_name,
        max_history_messages=active_settings.hader.max_history_messages,
    )


def _run_hader_session(initial_request: str | None = None, once: bool = False) -> None:
    session = _create_hader_session()
    if once:
        if not initial_request or not initial_request.strip():
            console.print(Panel("一次性模式需要提供 --request。", title="参数缺失", border_style="yellow"))
            return
        session.run_once(initial_request)
        return

    session.run(initial_request=initial_request)


@config_app.command("show")
def config_show(
    config_path: str | None = typer.Option(None, "--config", help="显式配置文件路径"),
):
    """显示合并后的有效配置，敏感字段会被隐藏。"""
    loaded = load_settings(config_path)
    rendered = yaml.safe_dump(safe_dump_settings(loaded), allow_unicode=True, sort_keys=False)
    console.print(Panel(rendered, title="有效配置", border_style="cyan"))


@config_app.command("init")
def config_init(
    path: str = typer.Option("voss.yaml", "--path", help="要生成的配置文件路径"),
):
    """生成示例配置文件，不覆盖已有文件。"""
    try:
        init_config(Path(path))
    except FileExistsError as exc:
        console.print(Panel(str(exc), title="配置已存在", border_style="yellow"))
        raise typer.Exit(code=1)
    console.print(Panel(f"已生成配置文件: {path}", title="配置初始化完成", border_style="green"))


@extensions_app.command("list")
def extensions_list():
    """列出配置中启用或可发现的扩展，不加载未启用扩展。"""
    discovered = discover_extensions()
    if not discovered:
        console.print(Panel("未发现扩展。", title="扩展列表", border_style="cyan"))
        return

    table = Table(box=box.SIMPLE_HEAVY)
    table.add_column("名称", style="cyan")
    table.add_column("版本")
    table.add_column("启用")
    table.add_column("来源")
    for extension in discovered:
        table.add_row(
            extension.name,
            extension.version,
            "yes" if extension.enabled else "no",
            extension.source,
        )
    console.print(table)


@extensions_app.command("enable")
def extensions_enable(name: str):
    """在用户配置中启用扩展，不立即加载扩展代码。"""
    set_extension_enabled(name, True)
    console.print(
        Panel(
            f"已启用扩展: {name}\n用户配置: {get_user_config_path()}",
            title="扩展配置已更新",
            border_style="green",
        )
    )


@extensions_app.command("disable")
def extensions_disable(name: str):
    """在用户配置中禁用扩展，不立即加载扩展代码。"""
    set_extension_enabled(name, False)
    console.print(
        Panel(
            f"已禁用扩展: {name}\n用户配置: {get_user_config_path()}",
            title="扩展配置已更新",
            border_style="green",
        )
    )


@app.callback()
def root(ctx: typer.Context) -> None:
    """启动工珮 VOSS。无子命令时默认进入 hader 交互模式。"""
    if ctx.invoked_subcommand is None:
        _sync_state_from_authorization()
        _run_hader_session()


@app.command()
def auth_declare(target: str = typer.Option(..., help="被测目标地址")):
    """声明授权 - 通过命令行直接声明授权"""
    _ensure_base_state()
    _header("声明授权", f"目标: {target}")
    
    # 执行声明授权
    success, message = auth_checker.authorize_with_declaration(target)
    
    if success:
        # 更新状态机状态
        state_machine.transition(VossState.DECLARED_AUTH, target=target)
        state_machine.transition(VossState.READY)
        document = auth_checker.get_current_auth()
        if document is not None:
            console.print(_auth_table(document))
        console.print(Panel(str(message), title="授权完成", border_style="green"))
    else:
        console.print(Panel(str(message), title="授权失败", border_style="red"))

@app.command()
def auth_document(
    target: str = typer.Option(..., help="被测目标地址"),
    file: str = typer.Option(..., help="授权文件路径")
):
    """正式文档授权 - 通过上传授权文件进行授权"""
    _ensure_base_state()
    _header("正式文档授权", f"目标: {target}\n授权文件: {file}")
    
    # 执行正式文档授权
    success, message = auth_checker.authorize_with_document(target, file)
    
    if success:
        # 更新状态机状态
        state_machine.transition(VossState.DOCUMENT_AUTH, target=target, document_path=file)
        state_machine.transition(VossState.READY)
        document = auth_checker.get_current_auth()
        if document is not None:
            console.print(_auth_table(document))
        console.print(Panel(str(message), title="授权完成", border_style="green"))
    else:
        console.print(Panel(str(message), title="授权失败", border_style="red"))

@app.command()
def hader(
    request: str = typer.Option("", help="授权渗透测试请求"),
    once: bool = typer.Option(False, "--once", help="只执行单轮请求后退出"),
):
    """hader 智能体 - 进入持续交互会话"""
    _sync_state_from_authorization()
    _run_hader_session(initial_request=request or None, once=once)

@app.command()
def status():
    """查看授权状态"""
    document = _sync_state_from_authorization()
    _header("授权状态")

    if document is None:
        console.print(Panel("当前无授权记录，请使用 auth-declare 或 auth-document 完成授权。", border_style="yellow"))
    else:
        console.print(_auth_table(document))

    console.print(Panel(state_machine.current_state.value, title="当前状态机状态", border_style="blue"))

# 主函数
app.add_typer(config_app, name="config")
app.add_typer(extensions_app, name="extensions")
main = app

if __name__ == "__main__":
    # 初始化状态机
    _ensure_base_state()
    app()
