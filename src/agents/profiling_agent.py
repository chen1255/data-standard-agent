"""
Agent 1：数据画像 / 质量诊断 Agent。

职责：加载数据 → 建立字段映射 → 逐字段质量校验 → 计算六大质量维度 →
输出结构化 QualityReport。它是清洗 Agent 的"眼睛"。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd

from ..core.state import EventLog
from ..standards.models import (
    DatasetStandard,
    QualityIssue,
    QualityReport,
    Severity,
)
from ..tools.data_tools import is_missing, validate_value


class ProfilingAgent:
    """数据质量画像 Agent。"""

    def __init__(self, standard: DatasetStandard, logger: Optional[EventLog] = None, verbose: bool = True):
        self.standard = standard
        self.logger = logger or EventLog()
        self.verbose = verbose

    def build_column_mapping(self, df: pd.DataFrame) -> Dict[str, str]:
        """将原始列名映射到标准字段名（支持别名与模糊匹配）。"""
        mapping: Dict[str, str] = {}
        for col in df.columns:
            matched = self.standard.field(str(col))
            if matched:
                mapping[str(col)] = matched.name
        self.logger.emit("ProfilingAgent", "字段映射完成", mapping=mapping)
        return mapping

    def profile(self, df: pd.DataFrame, dataset_name: str = "dataset") -> QualityReport:
        """执行完整画像，返回质量报告。"""
        mapping = self.build_column_mapping(df)
        issues: List[QualityIssue] = []

        for col, std_field_name in mapping.items():
            field = self.standard.field(std_field_name)
            if field is None:
                continue
            for idx, value in enumerate(df[col].tolist()):
                issues.extend(validate_value(value, field, row=idx, column=col))

            # 唯一性校验
            if field.unique:
                seen: Dict[str, int] = {}
                for idx, value in enumerate(df[col].tolist()):
                    key = str(value).strip().lower()
                    if is_missing(value, field):
                        continue
                    if key in seen:
                        issues.append(
                            QualityIssue(
                                row=idx, column=col, standard_field=field.name,
                                issue_type="duplicate", severity=Severity.WARNING,
                                original_value=value,
                                detail=f"与第 {seen[key]} 行重复",
                                suggestion="去重或合并记录",
                            )
                        )
                    else:
                        seen[key] = idx

        report = QualityReport(
            dataset=dataset_name,
            standard=self.standard.name,
            total_rows=len(df),
            total_columns=len(df.columns),
            column_mapping=mapping,
            issues=issues,
        )
        report.dimension_scores = self._dimension_scores(df, mapping, issues)
        report.overall_score = self._overall(report.dimension_scores)
        self.logger.emit(
            "ProfilingAgent", "质量画像完成",
            issues=len(issues), score=round(report.overall_score, 2),
        )
        return report

    def _dimension_scores(
        self, df: pd.DataFrame, mapping: Dict[str, str], issues: List[QualityIssue]
    ) -> Dict[str, float]:
        """按数据治理六大质量维度计算 0-100 得分。"""
        total_cells = max(len(df) * len(mapping), 1)
        by_type: Dict[str, int] = {}
        for i in issues:
            by_type[i.issue_type] = by_type.get(i.issue_type, 0) + 1

        def score_from(issue_types: List[str]) -> float:
            bad = sum(by_type.get(t, 0) for t in issue_types)
            return round(max(0.0, 100.0 * (1 - bad / total_cells)), 2)

        return {
            "完整性": score_from(["missing", "missing_placeholder"]),
            "唯一性": score_from(["duplicate"]),
            "有效性": score_from(["format", "enum", "invalid_type", "range", "outlier"]),
            "一致性": score_from(["enum"]),
            "准确性": score_from(["outlier", "range"]),
            "及时性": score_from(["format"]),
        }

    @staticmethod
    def _overall(scores: Dict[str, float]) -> float:
        weights = {
            "完整性": 0.25, "唯一性": 0.15, "有效性": 0.25,
            "一致性": 0.15, "准确性": 0.15, "及时性": 0.05,
        }
        return round(sum(scores.get(k, 0) * w for k, w in weights.items()), 2)

    def render_report(self, report: QualityReport) -> str:
        """生成人类可读的报告（用于 CLI / 赛事演示）。"""
        lines = [
            f"📊 数据质量画像报告 — {report.dataset}",
            f"   标准: {report.standard}  |  数据规模: {report.total_rows} 行 × {report.total_columns} 列",
            f"   综合得分: {report.overall_score:.2f}/100  |  严重问题: {report.critical_count()} 项",
            "",
            "   质量维度:",
        ]
        for k, v in report.dimension_scores.items():
            bar = "█" * int(v / 10) + "░" * (10 - int(v / 10))
            lines.append(f"     {k:<6} {bar} {v:>6.2f}")
        lines.append("")
        lines.append("   问题分布:")
        for k, v in report.issues_by_type().items():
            lines.append(f"     • {k}: {v}")
        return "\n".join(lines)
