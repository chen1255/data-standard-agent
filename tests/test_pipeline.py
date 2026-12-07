"""核心功能单元测试：确保清洗规则与流水线可复现。"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from src.agents import GovernancePipeline
from src.standards import FieldStandard, FieldType, default_registry
from src.tools.data_tools import clean_value, parse_date, parse_number, normalize_enum


def test_clean_value_enum_alias():
    field = FieldStandard(name="gender", type=FieldType.STRING, enum_values=["男", "女", "未知"])
    assert clean_value("M", field)[0] == "男"
    assert clean_value("female", field)[0] == "女"


def test_clean_value_phone():
    field = FieldStandard(name="phone", type=FieldType.PHONE, pattern=r"^1[3-9]\d{9}$")
    assert clean_value("+86 138-0000-0001", field)[0] == "13800000001"


def test_parse_date_formats():
    assert parse_date("2023/1/5") == ("2023-01-05", True)
    assert parse_date("20230106") == ("2023-01-06", True)
    assert parse_date("2023年1月7日") == ("2023-01-07", True)


def test_parse_number_with_units():
    field = FieldStandard(name="amount", type=FieldType.CURRENCY)
    assert parse_number("1.2万", field)[0] == 12000
    assert parse_number("￥5,000", field)[0] == 5000
    assert parse_number("$100", field)[0] == 100  # 默认汇率字段未提供时不换算符号


def test_pipeline_improves_quality():
    root = Path(__file__).resolve().parents[1]
    data = root / "examples" / "dirty_customers.csv"
    std = default_registry.get("客户主数据标准")
    result = GovernancePipeline(std).run(data)
    assert result.final_report.overall_score > result.report.overall_score
    assert result.cleaning.rows_after < result.cleaning.rows_before  # 去重生效
    assert len(result.cleaning.actions) > 10


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-v"]))
