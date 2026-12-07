"""
编程式演示：展示 Agent 流水线的完整调用方式。

运行：python examples/demo.py
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agents import GovernancePipeline
from src.core.state import EventLog
from src.standards import default_registry


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    src = root / "examples" / "dirty_customers.csv"
    out = root / "data" / "output" / "cleaned_customers.csv"

    std = default_registry.get("客户主数据标准")
    pipeline = GovernancePipeline(std, use_llm=False)

    result = pipeline.run(src, output_path=out)

    print("=" * 60)
    print("DataStandardAgent · 数据清洗与标准化演示")
    print("=" * 60)
    print(pipeline.logger.render())
    print("-" * 60)
    print(result.summary)
    print("-" * 60)
    print("清洗动作统计:", result.cleaning.actions_by_type())
    print("处理前维度得分:", result.report.dimension_scores)
    print("处理后维度得分:", result.final_report.dimension_scores)
    print(f"结果文件: {result.cleaning.output_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
