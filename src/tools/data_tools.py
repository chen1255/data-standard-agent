"""
数据清洗与标准化原子工具集。

既作为规则引擎的核心实现，也包装为 LangChain Tool 供 LLM Agent 调用。
所有函数均为纯函数，便于单测与赛事复现。
"""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from ..standards.models import (
    FieldStandard,
    QualityIssue,
    Severity,
)


# ---------------------------------------------------------------------------
# 基础工具函数
# ---------------------------------------------------------------------------

def is_missing(value: Any, field: Optional[FieldStandard] = None) -> bool:
    """判断值是否为空（含 NaN、None、占位符）。"""
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if isinstance(value, str):
        v = value.strip().lower()
        placeholders = {"", "null", "none", "nan", "n/a", "na", "-", "--", "未知", "无", "未知"}
        if field and field.nullable_values:
            placeholders |= {p.lower() for p in field.nullable_values}
        return v in placeholders
    return False


def to_halfwidth(text: str) -> str:
    """全角字符转半角（NFKC 归一化），解决中文输入法的全角数字/字母问题。"""
    return unicodedata.normalize("NFKC", text)


def collapse_spaces(text: str) -> str:
    """合并连续空白字符并去除首尾空格。"""
    return re.sub(r"\s+", " ", text).strip()


# 枚举别名映射：将常见的同义/缩写写法映射到标准枚举值
_ENUM_ALIASES: Dict[str, Dict[str, str]] = {
    "gender": {
        "m": "男", "male": "男", "男人": "男", "男性": "男", "boy": "男",
        "f": "女", "female": "女", "女人": "女", "女性": "女", "girl": "女",
        "u": "未知", "unknown": "未知", "不详": "未知", "保密": "未知",
    },
    "city": {
        "北京市": "北京", "bj": "北京", "beijing": "北京", "北京": "北京",
        "上海市": "上海", "sh": "上海", "shanghai": "上海",
        "广州市": "广州", "gz": "广州", "guangzhou": "广州",
        "深圳市": "深圳", "sz": "深圳", "shenzhen": "深圳",
        "杭州市": "杭州", "hz": "杭州", "hangzhou": "杭州",
        "成都市": "成都", "cd": "成都", "chengdu": "成都",
    },
    "member_level": {
        "vip": "金卡", "黄金": "金卡", "gold": "金卡", "金": "金卡",
        "silver": "银卡", "银": "银卡", "普通会员": "普通", "normal": "普通",
        "钻石会员": "钻石", "diamond": "钻石", "黑金": "钻石",
    },
}


def normalize_enum(value: str, field: FieldStandard) -> Tuple[Optional[str], bool]:
    """将枚举值归一到标准枚举。返回 (标准值, 是否发生转换)。"""
    if not field.enum_values:
        return value, False
    raw = collapse_spaces(value)
    lowered = raw.lower()

    # 1) 先查别名表
    alias_map = _ENUM_ALIASES.get(field.name, {})
    if lowered in alias_map:
        mapped = alias_map[lowered]
        if field.enum_case_insensitive:
            for ev in field.enum_values:
                if ev.lower() == mapped.lower():
                    return ev, ev != raw
        return mapped, mapped != raw

    # 2) 直接在标准枚举中匹配（忽略大小写）
    if field.enum_case_insensitive:
        for ev in field.enum_values:
            if ev.lower() == lowered:
                return ev, ev != raw
    return raw, False


def parse_date(value: Any, fmt: str = "%Y-%m-%d") -> Tuple[Optional[str], bool]:
    """解析多种常见日期写法并输出标准格式。"""
    if isinstance(value, datetime):
        return value.strftime(fmt), True
    s = collapse_spaces(to_halfwidth(str(value)))
    candidates = [
        "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日",
        "%Y%m%d", "%y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M",
    ]
    for c in candidates:
        try:
            dt = datetime.strptime(s, c)
            out = dt.strftime(fmt)
            return out, out != s
        except ValueError:
            continue
    return None, False


def parse_number(value: Any, field: FieldStandard) -> Tuple[Optional[float], bool, List[str]]:
    """
    解析数值：处理千分位、货币符号、中文单位（万/千）与字符串后缀。
    返回 (数值, 是否转换, 动作说明列表)。
    """
    notes: List[str] = []
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        num = float(value)
        if math.isnan(num):
            return None, False, notes
        # 判断是否带单位（数值型不太可能，但保留）
        return num, False, notes

    s = collapse_spaces(to_halfwidth(str(value)))
    changed = s != str(value)

    # 单位换算：先识别后缀
    multiplier = 1.0
    for unit, factor in (field.unit_aliases or {}).items():
        if s.endswith(unit):
            multiplier = float(factor)
            s = s[: -len(unit)].strip()
            changed = True
            notes.append(f"识别单位「{unit}」，按系数 {factor} 换算为标准单位「{field.canonical_unit or '元'}」")
            break
    else:
        # 内置常见单位
        for unit, factor in (("万", 10000.0), ("千", 1000.0), ("k", 1000.0), ("K", 1000.0)):
            if s.endswith(unit):
                multiplier = factor
                s = s[: -len(unit)].strip()
                changed = True
                notes.append(f"识别单位「{unit}」，换算系数为 {factor:g}")
                break

    # 去除货币符号与千分位
    s = re.sub(r"[¥$￥€£,\s]", "", s)
    # 提取数字（含小数、负号）
    m = re.search(r"-?\d+\.?\d*", s)
    if not m:
        return None, False, notes
    num = float(m.group()) * multiplier
    if s != str(value).strip():
        changed = True
    return num, changed, notes


def clean_value(value: Any, field: FieldStandard) -> Tuple[Any, List[Dict[str, Any]]]:
    """
    按字段标准清洗并标准化单个值。

    返回 (标准化后的值, 动作列表)。每个动作含 action_type / before / after / reason。
    """
    actions: List[Dict[str, Any]] = []

    def record(action: str, before: Any, after: Any, reason: str) -> None:
        actions.append(
            {"action_type": action, "before": before, "after": after, "reason": reason}
        )

    # 1) 空值处理
    if is_missing(value, field):
        if not is_missing(value):  # 占位符 -> 空
            record("missing_placeholder_to_null", value, None, f"占位符按标准视为空值")
        return None, actions

    original = value

    # 2) 字符串统一：全角转半角 + 去首尾空格 + 合并空白
    if isinstance(value, str):
        v = collapse_spaces(to_halfwidth(value))
        if v != value:
            record("whitespace_and_width_normalized", value, v, "统一半角字符并合并空白")
        value = v

    # 3) 按字段类型/名称做专项清洗
    name = field.name.lower()

    if name == "phone":
        raw = str(value)
        # Excel 常把长手机号保存为科学计数法（如 1.37E+10 = 13700000000），先还原
        if re.fullmatch(r"\d+\.?\d*[eE]\+?\d+", raw.replace(" ", "")):
            raw = str(int(float(raw)))
            record("phone_scientific_restored", value, raw, "还原 Excel 科学计数法为完整号码")
        digits = re.sub(r"\D", "", raw)
        if digits.startswith("86") and len(digits) == 13:
            digits = digits[2:]
        if digits != str(value):
            record("phone_digits_extracted", value, digits, "提取纯数字并去除 +86/空格/横线")
        value = digits

    elif name == "id_card":
        v = str(value).replace(" ", "").replace("-", "")
        if len(v) == 18 and v[-1] == "x":
            v = v[:-1] + "X"
        if v != str(value):
            record("id_card_normalized", value, v, "去除分隔符并统一校验位为大写 X")
        value = v

    elif field.enum_values:
        mapped, changed = normalize_enum(str(value), field)
        if changed:
            record("enum_normalized", value, mapped, f"按枚举别名表归一到标准值「{mapped}」")
        value = mapped

    elif field.type in ("integer", "float", "currency", "percent"):
        num, changed, notes = parse_number(value, field)
        for note in notes:
            record("unit_converted", value, num, note)
        if num is not None:
            if field.type == "integer":
                num = int(round(num))
            if changed and not notes:
                record("type_coerced", value, num, f"转换为标准类型 {field.type.value}")
            value = num

    elif field.type == "date":
        parsed, changed = parse_date(value, field.date_format or "%Y-%m-%d")
        if parsed:
            if changed:
                record("date_format_normalized", value, parsed, "解析多种日期写法并统一标准格式")
            value = parsed

    elif field.type == "email":
        v = str(value).lower()
        if v != str(value):
            record("email_lowercased", value, v, "邮箱统一小写")
        value = v

    # 4) 格式字段（如 customer_id / sku）：大写 + 空白清理
    if field.pattern and not field.enum_values and name not in ("phone", "id_card", "email"):
        v = str(value).upper().replace(" ", "")
        if v != str(value):
            record("format_uppercased", value, v, "按标准格式统一大写并去除空格")
        value = v

    # 5) 数值/日期越界处理（置空并记录）
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if field.min_value is not None and value < field.min_value:
            record("out_of_range_to_null", value, None, f"低于最小值 {field.min_value}，置空")
            return None, actions
        if field.max_value is not None and value > field.max_value:
            record("out_of_range_to_null", value, None, f"超过最大值 {field.max_value}，置空")
            return None, actions

    if original != value and not actions:
        record("value_normalized", original, value, "按数据标准归一化")

    return value, actions


# ---------------------------------------------------------------------------
# 质量校验
# ---------------------------------------------------------------------------

def validate_value(
    value: Any, field: FieldStandard, row: Optional[int], column: str
) -> List[QualityIssue]:
    """校验单个值是否符合标准，返回质量问题列表。"""
    issues: List[QualityIssue] = []

    if is_missing(value, field):
        if field.required:
            issues.append(
                QualityIssue(
                    row=row, column=column, standard_field=field.name,
                    issue_type="missing", severity=Severity.CRITICAL,
                    original_value=value, detail="必填字段为空",
                    suggestion="根据业务规则补全，或标记为缺失需要人工确认",
                )
            )
        return issues

    s = str(value)
    if field.pattern and not re.match(field.pattern, s):
        issues.append(
            QualityIssue(
                row=row, column=column, standard_field=field.name,
                issue_type="format", severity=Severity.WARNING,
                original_value=value,
                detail=f"不符合格式约束 {field.pattern}",
                suggestion="按标准格式清洗（如去除空格、统一大小写/日期格式）",
            )
        )

    if field.enum_values and s not in field.enum_values:
        issues.append(
            QualityIssue(
                row=row, column=column, standard_field=field.name,
                issue_type="enum", severity=Severity.WARNING,
                original_value=value, detail=f"不在标准枚举 {field.enum_values} 中",
                suggestion="通过枚举别名表归一到标准值",
            )
        )

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if field.min_value is not None and value < field.min_value:
            issues.append(
                QualityIssue(
                    row=row, column=column, standard_field=field.name,
                    issue_type="range", severity=Severity.WARNING,
                    original_value=value, detail=f"小于最小值 {field.min_value}",
                    suggestion="按极值或空值处理",
                )
            )
        if field.max_value is not None and value > field.max_value:
            issues.append(
                QualityIssue(
                    row=row, column=column, standard_field=field.name,
                    issue_type="outlier", severity=Severity.WARNING,
                    original_value=value, detail=f"大于最大值 {field.max_value}",
                    suggestion="识别为异常值，置空或人工复核",
                )
            )
    elif field.type in ("integer", "float", "currency", "percent"):
        issues.append(
            QualityIssue(
                row=row, column=column, standard_field=field.name,
                issue_type="invalid_type", severity=Severity.WARNING,
                original_value=value, detail=f"应为数值类型，实际为 {type(value).__name__}",
                suggestion="提取数字并转换单位",
            )
        )

    return issues


# ---------------------------------------------------------------------------
# LangChain 工具包装（可选）
# ---------------------------------------------------------------------------

def build_langchain_tools() -> list:
    """将核心能力包装为 LangChain Tool，供 LLM Agent 调用。"""
    try:
        from langchain_core.tools import tool
    except ImportError:
        return []

    @tool("standardize_value", description="按字段数据标准清洗并标准化一个值，返回处理后的值和动作说明")
    def standardize_value(value: str, field_name: str, field_type: str) -> str:
        from ..standards.models import FieldType
        fs = FieldStandard(name=field_name, type=FieldType(field_type))
        cleaned, actions = clean_value(value, fs)
        return f"标准化结果: {cleaned!r}; 动作: {actions}"

    @tool("validate_date", description="校验日期是否符合 YYYY-MM-DD 标准格式")
    def validate_date(value: str) -> str:
        parsed, changed = parse_date(value)
        return f"解析结果: {parsed}, 发生转换: {changed}"

    return [standardize_value, validate_date]
