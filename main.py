"""
DataStandardAgent 命令行入口。

用法：
    python main.py standards            # 查看内置数据标准
    python main.py profile examples/dirty_customers.csv
    python main.py clean examples/dirty_customers.csv -o data/output/cleaned.csv
    python main.py demo                 # 一键运行内置演示
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.agents import GovernancePipeline, ProfilingAgent
from src.core.llm import llm_status
from src.standards import default_registry

app = typer.Typer(
    name="dsa",
    help="🛡️  DataStandardAgent — 智能数据清洗与标准化 Agent（数据治理竞赛方案）",
    add_completion=False,
)
console = Console()


@app.command()
def standards():
    """列出可用的数据标准。"""
    console.print(Panel(default_registry.describe(), title="📚 数据标准库", border_style="cyan"))


@app.command()
def profile(
    input_path: Path = typer.Argument(..., help="输入数据文件（CSV/XLSX/JSON）"),
    standard: Optional[str] = typer.Option(None, "--standard", "-s", help="数据标准名称"),
):
    """仅执行数据质量画像，输出诊断报告。"""
    std = default_registry.get(standard)
    console.print(f"[dim]使用标准：{std.name} v{std.version} | {llm_status()}[/dim]")
    df = pd.read_csv(input_path, encoding="utf-8-sig")
    agent = ProfilingAgent(std)
    report = agent.profile(df, dataset_name=input_path.stem)
    console.print(agent.render_report(report))

    table = Table(title="质量问题明细（前 15 条）")
    table.add_column("行", justify="right", style="dim")
    table.add_column("字段")
    table.add_column("类型")
    table.add_column("原值")
    table.add_column("问题")
    for i in report.issues[:15]:
        table.add_row(
            str(i.row or ""), i.column, i.issue_type,
            str(i.original_value)[:20], i.detail[:40],
        )
    console.print(table)


@app.command()
def clean(
    input_path: Path = typer.Argument(..., help="输入数据文件"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="输出文件路径"),
    standard: Optional[str] = typer.Option(None, "--standard", "-s", help="数据标准名称"),
    use_llm: bool = typer.Option(False, "--llm", help="启用 LLM 疑难修补（需配置 API Key）"),
):
    """运行完整治理流水线：画像 → 清洗 → 复检 → 输出。"""
    std = default_registry.get(standard)
    console.print(
        Panel(
            f"标准：[bold]{std.name}[/bold] v{std.version}\n"
            f"LLM：[bold]{'启用' if use_llm else '关闭'}[/bold]（{llm_status()}）",
            title="🚀 启动治理流水线",
            border_style="green",
        )
    )
    pipeline = GovernancePipeline(std, use_llm=use_llm)
    result = pipeline.run(input_path, output_path=output)

    before, after = result.report, result.final_report
    console.print(f"\n[bold]处理前[/bold]：{before.overall_score:.2f} 分  |  [bold]处理后[/bold]：{after.overall_score:.2f} 分")
    console.print(f"清洗动作：[cyan]{len(result.cleaning.actions)}[/cyan] 项  |  输出：{result.cleaning.output_path or '未保存'}")
    console.print(Panel(result.summary, title="📝 处理总结", border_style="yellow"))

    table = Table(title="清洗动作统计")
    table.add_column("动作类型")
    table.add_column("次数", justify="right")
    for k, v in result.cleaning.actions_by_type().items():
        table.add_row(k, str(v))
    console.print(table)


@app.command()
def demo():
    """一键运行内置脏数据演示（无需任何配置）。"""
    examples = Path(__file__).parent / "examples" / "dirty_customers.csv"
    out = Path(__file__).parent / "data" / "output" / "cleaned_customers.csv"
    console.print("[dim]运行内置演示数据集…[/dim]")
    clean(input_path=examples, output=out, standard=None, use_llm=False)


if __name__ == "__main__":
    app()
