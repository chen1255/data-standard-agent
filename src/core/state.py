"""流水线状态与可观测事件：借鉴 LangGraph 的状态驱动设计。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, TypedDict

from ..standards.models import CleaningResult, QualityReport


class PipelineState(TypedDict, total=False):
    """Agent 流水线在各节点间传递的共享状态。"""

    dataset_name: str
    input_path: str
    standard_name: str
    report: QualityReport
    cleaning: CleaningResult
    final_report: QualityReport
    summary: str
    errors: List[str]
    events: List[Dict[str, Any]]


class EventLog:
    """轻量事件日志：记录每个 Agent 节点的执行过程，便于赛事演示与复盘。"""

    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []

    def emit(self, agent: str, action: str, **payload: Any) -> None:
        self.events.append(
            {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "agent": agent,
                "action": action,
                **payload,
            }
        )

    def to_list(self) -> List[Dict[str, Any]]:
        return list(self.events)

    def render(self) -> str:
        lines = []
        for e in self.events:
            extra = " ".join(f"{k}={v}" for k, v in e.items() if k not in ("ts", "agent", "action"))
            lines.append(f"[{e['ts']}] {e['agent']} · {e['action']} {extra}")
        return "\n".join(lines)
