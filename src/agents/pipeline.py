"""
端到端编排：数据标准治理流水线。

流程：读取数据 → 质量画像 → 清洗标准化 → 复检 → 输出报告与结果文件。
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import pandas as pd

from ..core.llm import llm_status
from ..core.state import EventLog
from ..standards.models import DatasetStandard, PipelineResult
from .cleaning_agent import CleaningAgent
from .profiling_agent import ProfilingAgent


class GovernancePipeline:
    """数据治理流水线编排器。"""

    def __init__(
        self,
        standard: DatasetStandard,
        use_llm: bool = False,
        verbose: bool = True,
    ) -> None:
        self.standard = standard
        self.use_llm = use_llm
        self.verbose = verbose
        self.logger = EventLog()

    def run(
        self,
        input_path: Union[str, Path, pd.DataFrame],
        output_path: Optional[Union[str, Path]] = None,
        dataset_name: Optional[str] = None,
    ) -> PipelineResult:
        """运行完整流水线。"""
        # 1) 加载数据
        if isinstance(input_path, pd.DataFrame):
            df = input_path.copy()
            name = dataset_name or "dataframe"
            source = "DataFrame"
        else:
            path = Path(input_path)
            df = self._read(path)
            name = dataset_name or path.stem
            source = str(path)
        self.logger.emit("Pipeline", "数据加载完成", source=source, rows=len(df), cols=len(df.columns))

        # 2) 处理前画像
        profiler = ProfilingAgent(self.standard, self.logger, self.verbose)
        before_report = profiler.profile(df, dataset_name=name)

        # 3) 清洗与标准化
        cleaner = CleaningAgent(self.standard, self.logger, self.use_llm, self.verbose)
        cleaned_df, cleaning = cleaner.clean(df, before_report)

        # 4) 处理后复检
        after_report = profiler.profile(cleaned_df, dataset_name=name)
        cleaning.quality_after = after_report.overall_score

        # 5) 输出文件
        if output_path:
            out = Path(output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            cleaned_df.to_csv(out, index=False, encoding="utf-8-sig")
            cleaning.output_path = str(out)
            self.logger.emit("Pipeline", "结果已写出", path=str(out))

        # 6) 生成总结
        summary = self._summary(before_report, after_report, cleaning)
        self.logger.emit(
            "Pipeline", "流水线完成",
            before=before_report.overall_score, after=after_report.overall_score,
            llm=llm_status(),
        )

        return PipelineResult(
            standard_name=self.standard.name,
            report=before_report,
            cleaning=cleaning,
            final_report=after_report,
            summary=summary,
        )

    @staticmethod
    def _read(path: Path) -> pd.DataFrame:
        suffix = path.suffix.lower()
        if suffix in (".xlsx", ".xls"):
            return pd.read_excel(path)
        if suffix == ".json":
            return pd.read_json(path)
        return pd.read_csv(path, encoding="utf-8-sig")

    def _summary(self, before, after, cleaning) -> str:
        """生成处理总结（规则版，稳定可复现）。"""
        delta = round(after.overall_score - before.overall_score, 2)
        return (
            f"本次治理共执行 {len(cleaning.actions)} 项清洗动作，"
            f"处理 {cleaning.rows_before} 行数据（保留 {cleaning.rows_after} 行）。"
            f"数据质量综合得分由 {before.overall_score:.2f} 提升至 {after.overall_score:.2f}"
            f"（+{delta} 分）。"
        )
