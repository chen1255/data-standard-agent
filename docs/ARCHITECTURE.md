# 系统架构设计

## 1. 设计目标

数据治理竞赛的核心诉求是：**在真实脏数据上，按给定数据标准，产出可量化、可解释、可复现的治理结果**。围绕这一目标，本方案确立四条设计原则：

1. **标准驱动（Standard-Driven）**：所有清洗行为以数据标准契约为准绳，而非硬编码规则散落在代码里。
2. **混合智能（Hybrid Intelligence）**：确定性规则保证 95%+ 场景的稳定可复现，LLM 只处理规则难以决断的语义问题。
3. **可解释（Explainable）**：每个单元格的每次变换都有 action 记录（before/after/reason/source）。
4. **可降级（Graceful Degradation）**：无 API Key、无网络条件下仍可完整运行，评审环境零障碍。

## 2. 分层架构

| 层 | 模块 | 职责 |
|----|------|------|
| 契约层 | `src/standards/` | 定义字段标准元模型、内置标准、标准注册与 JSON 扩展 |
| 工具层 | `src/tools/data_tools.py` | 纯函数原子能力：全角归一、枚举映射、日期解析、单位换算、越界处理；并包装为 LangChain Tool |
| Agent 层 | `src/agents/` | Profiling Agent（诊断）、Cleaning Agent（修复）、Pipeline（编排） |
| 支撑层 | `src/core/` | LLM 工厂（可插拔）、事件日志、共享状态 |
| 交互层 | `main.py` | CLI 命令（standards / profile / clean / demo） |

## 3. 关键设计决策

### 3.1 为什么用「规则 + LLM」混合而非纯 LLM？

- **可复现性**：比赛评审需要相同输入得到相同输出，纯 LLM 的随机性不可控。
- **成本与速度**：逐单元格调用 LLM 成本高、延迟大；规则引擎在毫秒级完成全部确定性清洗。
- **智能补位**：对规则无法解析的罕见值（如非标准城市别名），LLM 基于上下文给出语义修复，体现 Agent 的智能性。

实现上通过 `use_llm` 开关与 `get_llm()` 工厂实现无缝切换：`get_llm()` 在未配置 `OPENAI_API_KEY` 时返回 `None`，Cleaning Agent 自动跳过 LLM 修补阶段。

### 3.2 数据标准元模型

`FieldStandard` 用 Pydantic 建模，关键字段：

- `type`：字段类型（string/integer/currency/date/phone/email…）
- `aliases`：列名别名，实现"原始数据列名 → 标准字段名"的自动映射
- `pattern`：正则格式约束
- `enum_values` + `_ENUM_ALIASES`：标准枚举 + 同义别名映射表
- `min_value/max_value`：值域与异常值判定
- `unit_aliases`：计量单位换算系数（万元 → 元）
- `nullable_values`：空值占位符集合

`DatasetStandard` 聚合多个字段标准，`StandardRegistry` 支持内置标准、动态注册与 JSON 文件加载，方便参赛时按赛题替换标准。

### 3.3 六维质量评分

质量分采用加权模型（总分 100）：

```
overall = 完整性×0.25 + 有效性×0.25 + 唯一性×0.15
        + 一致性×0.15 + 准确性×0.15 + 及时性×0.05
```

每个维度由对应问题类型的数量与总单元格数计算：`score = 100 × (1 - 问题数/总单元格数)`。治理前后用同一套评分函数，保证可比性。

### 3.4 状态与可观测性

`EventLog` 记录流水线每个节点的执行事件（时间、Agent、动作、参数），`PipelineResult` 聚合处理前后的质量报告、清洗动作明细与总结，构成完整的审计链。这既是工程实践，也是比赛中"过程可解释"的直接证据。

## 4. 扩展方向

- 接入 LangGraph 实现带循环与人工确认（Human-in-the-loop）的工作流
- 增加更多行业标准模板（金融、医疗、政务）
- 用向量库沉淀历史清洗案例，实现相似问题的检索增强
- 增加 Web UI（Streamlit / Gradio）便于评委交互体验
