"""
Agent 2：数据清洗 Agent。

采用「规则引擎为主 + LLM 增强为辅」的混合决策架构：
- 确定性规则负责 95% 的常规清洗（格式、类型、枚举、单位、越界）；
- LLM 仅对规则无法决断的疑难值给出语义级修复建议（可选启用）。
这种设计兼顾比赛场景的可复现性、低成本与智能性。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from ..core.llm import get_llm
from ..core.state import EventLog
from ..standards.models import (
    CleaningAction,
    CleaningResult,
    DatasetStandard,
    QualityReport,
)
from ..tools.data_tools import clean_value, is_missing


class CleaningAgent:
    """数据清洗与标准化 Agent。"""

    def __init__(
        self,
        standard: DatasetStandard,
        logger: Optional[EventLog] = None,
        use_llm: bool = False,
        verbose: bool = True,
    ) -> None:
        self.standard = standard
        self.logger = logger or EventLog()
        self.use_llm = use_llm
        self.verbose = verbose
        self.llm = get_llm() if use_llm else None

    def clean(self, df: pd.DataFrame, report: QualityReport) -> Tuple[pd.DataFrame, CleaningResult]:
        """执行清洗：先规则标准化，再去重，最后可选 LLM 疑难修补。"""
        # 统一转为 object dtype，避免 pandas 3.x Arrow 字符串列无法写入数值
        out = df.copy().astype(object)
        actions: List[CleaningAction] = []
        mapping = report.column_mapping

        # 阶段 1：逐单元格规则清洗
        for col, std_name in mapping.items():
            field = self.standard.field(std_name)
            if field is None:
                continue
            for idx, value in enumerate(out[col].tolist()):
                cleaned, step_actions = clean_value(value, field)
                out.at[idx, col] = cleaned
                for step in step_actions:
                    actions.append(
                        CleaningAction(
                            row=idx, column=col,
                            action_type=step["action_type"],
                            before=step["before"], after=step["after"],
                            reason=step["reason"], source="rule",
                        )
                    )
        self.logger.emit("CleaningAgent", "规则清洗完成", actions=len(actions))

        # 阶段 2：唯一性去重
        out, dedup_actions = self._dedupe(out, mapping)
        actions.extend(dedup_actions)
        if dedup_actions:
            self.logger.emit("CleaningAgent", "重复记录去重", removed=len(dedup_actions))

        # 阶段 3：LLM 疑难修补（可选）
        if self.llm is not None:
            llm_actions = self._llm_repair(out, mapping, report)
            actions.extend(llm_actions)
            self.logger.emit("CleaningAgent", "LLM 疑难修补完成", actions=len(llm_actions))

        result = CleaningResult(
            dataset=report.dataset,
            rows_before=len(df), rows_after=len(out),
            actions=actions, quality_before=report.overall_score,
        )
        return out, result

    def _dedupe(
        self, df: pd.DataFrame, mapping: Dict[str, str]
    ) -> Tuple[pd.DataFrame, List[CleaningAction]]:
        """按唯一性字段去重，保留首次出现的记录。"""
        unique_cols = [
            col for col, std_name in mapping.items()
            if (f := self.standard.field(std_name)) and f.unique
        ]
        if not unique_cols:
            return df, []
        before_len = len(df)
        df = df.drop_duplicates(subset=unique_cols, keep="first").reset_index(drop=True)
        removed = before_len - len(df)
        return df, [
            CleaningAction(
                column=",".join(unique_cols), action_type="duplicate_removed",
                before=before_len, after=len(df),
                reason=f"按唯一性字段去重，移除 {removed} 条重复记录", source="rule",
            )
        ] if removed else []

    def _llm_repair(
        self, df: pd.DataFrame, mapping: Dict[str, str], report: QualityReport
    ) -> List[CleaningAction]:
        """
        对规则处理后仍不合规的少量值，调用 LLM 给出语义修复建议。
        LLM 输出限定为 JSON，解析失败则安全跳过。
        """
        unresolved: List[Dict[str, Any]] = []
        for col, std_name in mapping.items():
            field = self.standard.field(std_name)
            if field is None:
                continue
            for idx, value in enumerate(df[col].tolist()):
                if is_missing(value, field):
                    continue
                s = str(value)
                if field.pattern and not re.match(field.pattern, s):
                    unresolved.append(
                        {"row": idx, "column": col, "field": field.name,
                         "value": s, "pattern": field.pattern,
                         "enum": field.enum_values, "desc": field.description}
                    )

        if not unresolved:
            return []

        prompt = (
            "你是数据治理专家。以下字段值不符合数据标准，请为每个值给出修复建议。\n"
            "仅输出 JSON 数组，每项格式：{\"row\": 行号, \"column\": 列名, \"fixed\": 修复后的值, \"reason\": 简要理由}。\n"
            "无法可靠修复的项，fixed 设为 null。不要输出其他文字。\n\n"
            + json.dumps(unresolved[:20], ensure_ascii=False, indent=2)
        )
        try:
            response = self.llm.invoke(prompt)
            content = response.content if hasattr(response, "content") else str(response)
            match = re.search(r"\[.*\]", content, re.DOTALL)
            if not match:
                return []
            suggestions = json.loads(match.group())
        except Exception as exc:  # noqa: BLE001 - 保证比赛环境稳定降级
            self.logger.emit("CleaningAgent", "LLM 修补失败，已降级", error=str(exc)[:120])
            return []

        actions: List[CleaningAction] = []
        for item in suggestions:
            try:
                row, col, fixed = item["row"], item["column"], item.get("fixed")
                if fixed is None or row is None or col not in df.columns:
                    continue
                before = df.at[row, col]
                df.at[row, col] = fixed
                actions.append(
                    CleaningAction(
                        row=row, column=col, action_type="llm_semantic_repair",
                        before=before, after=fixed,
                        reason=item.get("reason", "LLM 语义修复"), source="llm",
                    )
                )
            except (KeyError, TypeError, IndexError):
                continue
        return actions
