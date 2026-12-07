"""
数据标准核心模型定义。

本模块定义比赛方案中的「数据标准元模型」：用统一的数据结构描述
字段类型、格式、枚举、值域、必填性、唯一性等约束，供后续 Agent
在画像、清洗、标准化三个阶段共享同一份"标准契约"。
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class FieldType(str, Enum):
    """标准字段类型枚举。覆盖数据治理中常见的基础与业务类型。"""

    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    EMAIL = "email"
    PHONE = "phone"
    ID_CARD = "id_card"
    CURRENCY = "currency"
    PERCENT = "percent"


class Severity(str, Enum):
    """质量问题严重程度。"""

    CRITICAL = "critical"  # 阻断：必须修复
    WARNING = "warning"    # 警告：建议修复
    INFO = "info"          # 提示：可接受


class FieldStandard(BaseModel):
    """单个字段的数据标准定义（标准契约）。"""

    name: str = Field(description="标准字段名")
    type: FieldType = Field(description="标准数据类型")
    aliases: List[str] = Field(default_factory=list, description="字段名别名，用于字段映射")
    required: bool = Field(default=True, description="是否允许为空")
    unique: bool = Field(default=False, description="是否要求唯一")
    nullable_values: List[str] = Field(
        default_factory=lambda: ["", "null", "none", "n/a", "na", "-", "未知", "无"],
        description="被视为空值的占位符",
    )
    enum_values: Optional[List[str]] = Field(default=None, description="允许的枚举值")
    enum_case_insensitive: bool = Field(default=True, description="枚举匹配是否忽略大小写")
    min_value: Optional[float] = Field(default=None, description="数值最小值")
    max_value: Optional[float] = Field(default=None, description="数值最大值")
    pattern: Optional[str] = Field(default=None, description="正则格式约束")
    date_format: Optional[str] = Field(default=None, description="日期格式，如 %Y-%m-%d")
    canonical_unit: Optional[str] = Field(default=None, description="标准计量单位")
    unit_aliases: Dict[str, float] = Field(
        default_factory=dict, description="单位别名到标准单位的换算系数"
    )
    description: str = Field(default="", description="字段业务含义")

    @field_validator("name")
    @classmethod
    def normalize_name(cls, v: str) -> str:
        return v.strip()

    def matches_alias(self, column: str) -> bool:
        """判断某个数据列名是否匹配本字段标准（含别名与大小写归一）。"""
        candidates = {self.name.lower(), *[a.lower() for a in self.aliases]}
        return column.strip().lower().replace(" ", "_") in candidates


class DatasetStandard(BaseModel):
    """一个数据集的完整标准定义。"""

    name: str = Field(description="标准名称")
    version: str = Field(default="1.0.0", description="标准版本")
    description: str = Field(default="", description="标准说明")
    fields: List[FieldStandard] = Field(description="字段标准列表")

    def field(self, name: str) -> Optional[FieldStandard]:
        """按标准字段名或别名查找字段标准。"""
        for f in self.fields:
            if f.name.lower() == name.strip().lower() or f.matches_alias(name):
                return f
        return None


class QualityIssue(BaseModel):
    """一条数据质量问题记录。"""

    row: Optional[int] = Field(default=None, description="行号（0-based，不含表头）")
    column: str = Field(description="列名")
    standard_field: str = Field(description="对应标准字段名")
    issue_type: str = Field(description="问题类型：missing/invalid_type/enum/range/format/duplicate/outlier")
    severity: Severity = Field(default=Severity.WARNING, description="严重程度")
    original_value: Any = Field(default=None, description="原始值")
    detail: str = Field(default="", description="问题描述")
    suggestion: str = Field(default="", description="修复建议")


class QualityReport(BaseModel):
    """数据质量画像报告。"""

    dataset: str = Field(description="数据集名称")
    standard: str = Field(description="使用的标准名称")
    total_rows: int = Field(default=0, description="总行数")
    total_columns: int = Field(default=0, description="总列数")
    column_mapping: Dict[str, str] = Field(
        default_factory=dict, description="原始列名 -> 标准字段名 的映射"
    )
    issues: List[QualityIssue] = Field(default_factory=list, description="质量问题列表")
    dimension_scores: Dict[str, float] = Field(
        default_factory=dict,
        description="六大质量维度得分：完整性/唯一性/有效性/一致性/准确性/及时性",
    )
    overall_score: float = Field(default=0.0, description="综合质量得分（0-100）")

    def issues_by_type(self) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for issue in self.issues:
            result[issue.issue_type] = result.get(issue.issue_type, 0) + 1
        return dict(sorted(result.items(), key=lambda x: -x[1]))

    def critical_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.CRITICAL)


class CleaningAction(BaseModel):
    """一次清洗/标准化动作。"""

    row: Optional[int] = Field(default=None, description="行号")
    column: str = Field(description="列名")
    action_type: str = Field(description="动作类型")
    before: Any = Field(default=None, description="处理前的值")
    after: Any = Field(default=None, description="处理后的值")
    reason: str = Field(default="", description="决策理由（LLM 或规则生成）")
    source: str = Field(default="rule", description="决策来源：rule / llm")


class CleaningResult(BaseModel):
    """清洗与标准化结果。"""

    dataset: str = Field(description="数据集名称")
    rows_before: int = Field(default=0, description="处理前行数")
    rows_after: int = Field(default=0, description="处理后行数")
    actions: List[CleaningAction] = Field(default_factory=list, description="所有处理动作")
    output_path: Optional[str] = Field(default=None, description="输出文件路径")
    quality_before: float = Field(default=0.0, description="处理前质量分")
    quality_after: float = Field(default=0.0, description="处理后质量分")

    def actions_by_type(self) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for a in self.actions:
            result[a.action_type] = result.get(a.action_type, 0) + 1
        return dict(sorted(result.items(), key=lambda x: -x[1]))


class PipelineResult(BaseModel):
    """端到端流水线最终结果。"""

    standard_name: str = Field(description="使用的数据标准")
    report: QualityReport = Field(description="处理前质量报告")
    cleaning: CleaningResult = Field(description="清洗结果")
    final_report: QualityReport = Field(description="处理后质量报告")
    summary: str = Field(default="", description="Agent 生成的处理总结")
