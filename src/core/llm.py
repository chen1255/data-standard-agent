"""
LLM 工厂：可选启用大模型增强，未配置时自动降级到内置规则引擎。

设计原则：比赛评审环境通常没有 API Key，因此项目必须在"零配置"下
完整可运行；同时保留 LLM 接口，使智能决策能力可插拔。
"""

from __future__ import annotations

import os
from typing import Any, Optional

from dotenv import load_dotenv

load_dotenv()


class LLMUnavailableError(RuntimeError):
    """当请求 LLM 但未配置时抛出。"""


def is_llm_available() -> bool:
    """判断是否配置了可用的 LLM。"""
    return bool(os.getenv("OPENAI_API_KEY"))


def get_llm(temperature: float = 0.0, **kwargs: Any) -> Optional[Any]:
    """
    获取 LangChain ChatModel 实例；未配置 API Key 时返回 None。

    支持 OpenAI 及任何兼容 OpenAI 协议的服务（通过 OPENAI_BASE_URL）。
    """
    if not is_llm_available():
        return None
    try:
        from langchain_openai import ChatOpenAI
    except ImportError as exc:  # pragma: no cover
        raise LLMUnavailableError(
            "检测到 OPENAI_API_KEY，但未安装 langchain-openai。请执行 pip install -r requirements.txt"
        ) from exc

    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        base_url=os.getenv("OPENAI_BASE_URL") or None,
        temperature=temperature,
        api_key=os.getenv("OPENAI_API_KEY"),
        max_retries=2,
        **kwargs,
    )


def llm_status() -> str:
    """返回当前 LLM 状态描述，用于 CLI 展示。"""
    if is_llm_available():
        return f"已启用 LLM（{os.getenv('OPENAI_MODEL', 'gpt-4o-mini')}）"
    return "未配置 API Key → 使用内置规则引擎（零依赖可运行）"
