"""数据标准注册表：支持内置标准、JSON 文件加载与动态注册。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from .builtin import BUILTIN_STANDARDS, DEFAULT_STANDARD_NAME
from .models import DatasetStandard


class StandardRegistry:
    """管理可用数据标准的注册表。"""

    def __init__(self) -> None:
        self._standards: Dict[str, DatasetStandard] = dict(BUILTIN_STANDARDS)

    @property
    def names(self) -> List[str]:
        return list(self._standards.keys())

    def get(self, name: Optional[str] = None) -> DatasetStandard:
        """获取标准；未指定时返回默认标准。"""
        key = name or DEFAULT_STANDARD_NAME
        if key in self._standards:
            return self._standards[key]
        # 支持模糊匹配
        for k, v in self._standards.items():
            if key.lower() in k.lower():
                return v
        raise KeyError(
            f"未找到数据标准: {key}。可用标准: {', '.join(self.names)}"
        )

    def register(self, standard: DatasetStandard) -> None:
        """动态注册一个标准对象。"""
        self._standards[standard.name] = standard

    def load_json(self, path: str | Path) -> DatasetStandard:
        """从 JSON 文件加载并注册标准。"""
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        standard = DatasetStandard.model_validate(data)
        self.register(standard)
        return standard

    def describe(self) -> str:
        lines = ["可用的数据标准："]
        for name, std in self._standards.items():
            lines.append(f"  • {name} (v{std.version}) — {len(std.fields)} 个字段")
        return "\n".join(lines)


# 全局默认注册表
default_registry = StandardRegistry()
