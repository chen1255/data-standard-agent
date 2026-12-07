# 🛡️ DataStandardAgent — 智能数据清洗与标准化 Agent

> 面向**数据治理 / 数据标准**竞赛的参赛项目：以「数据标准契约」为核心，用 **LangChain + LLM** 驱动的多 Agent 流水线，自动完成数据画像 → 质量诊断 → 清洗标准化 → 复检验收的端到端治理。

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![LangChain](https://img.shields.io/badge/LangChain-Agent-green.svg)](https://python.langchain.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 🎯 项目一句话

**把杂乱的真实业务数据，按可配置的数据标准，自动清洗成可信数据，并给出可复现的质量提升证据。**

---

## ✨ 核心亮点（评委视角）

| 亮点 | 说明 |
|------|------|
| 🧩 **标准即代码** | 用 Pydantic 定义数据标准元模型（类型/格式/枚举/值域/单位/唯一性），标准可配置、可版本化、可扩展 |
| 🤖 **混合决策架构** | 规则引擎保证可复现与低成本，LLM 仅对疑难值做语义修补，兼顾稳定性与智能性 |
| 🔍 **六维质量评估** | 完整性 / 唯一性 / 有效性 / 一致性 / 准确性 / 及时性，量化打分，治理前后可比 |
| 📜 **全链路可解释** | 每一步清洗都有动作记录（before / after / reason / source），可审计、可复盘 |
| 🔌 **零配置可运行** | 不配 API Key 也能完整跑通演示；配置后自动启用 LLM 增强，平滑升级 |
| 🏗️ **多 Agent 协作** | Profiling Agent → Cleaning Agent → 编排器，职责清晰，易替换易扩展 |

---

## 🏗️ 系统架构

```
                    ┌─────────────────────────────────────┐
                    │      数据标准契约 (JSON / 内置)       │
                    │  FieldStandard: 类型/格式/枚举/单位…  │
                    └──────────────────┬──────────────────┘
                                       │ 共享契约
   ┌──────────┐    ┌───────────────────▼───────────────────┐    ┌──────────┐
   │ 原始数据  │───▶│           GovernancePipeline           │───▶│ 标准化数据│
   │ (脏数据)  │    │  ① 加载 → ② 画像 → ③ 清洗 → ④ 复检     │    │ + 质量报告│
   └──────────┘    └───────────────────┬───────────────────┘    └──────────┘
                                       │
                    ┌──────────────────▼──────────────────┐
                    │                                     │
             ┌──────▼──────┐                    ┌─────────▼────────┐
             │ProfilingAgent│                    │  CleaningAgent   │
             │ 字段映射/校验 │                    │ 规则引擎 + LLM    │
             │ 六维质量打分  │                    │ 清洗/标准化/去重   │
             └─────────────┘                    └──────────────────┘
```

详细设计见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)，算法与评分说明见 [docs/COMPETITION.md](docs/COMPETITION.md)。

---

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 一键演示（零配置）

```bash
python examples/demo.py
```

你将看到质量分从 **85.72 → 97.27**，并输出清洗后的 `data/output/cleaned_customers.csv`。

### 3. 使用 CLI

```bash
python main.py standards                                   # 查看内置数据标准
python main.py profile examples/dirty_customers.csv        # 只做质量画像
python main.py clean examples/dirty_customers.csv \
    -o data/output/cleaned.csv                             # 完整治理流水线
python main.py demo                                        # 内置演示
```

### 4. 启用 LLM 增强（可选）

```bash
cp .env.example .env
# 编辑 .env 填入 OPENAI_API_KEY（兼容 OpenAI 协议的服务可填 OPENAI_BASE_URL）
python main.py clean examples/dirty_customers.csv --llm
```

未配置 API Key 时，项目**自动使用内置规则引擎**，功能完整可用。

---

## 📊 演示数据覆盖的脏数据场景

`examples/dirty_customers.csv` 内置了竞赛常见的 12 类脏数据：

| # | 场景 | 原始值示例 | 标准化结果 |
|---|------|-----------|-----------|
| 1 | 大小写/空格 | `cus-00001` / `CUS-00003 ` | `CUS-00001` |
| 2 | 全角字符 | ` 张三 ` | `张三` |
| 3 | 手机号分隔符 | `138-0000-0001` | `13800000001` |
| 4 | +86 前缀 | `+86 13900000002` | `13900000002` |
| 5 | 科学计数法 | `1.37E+10` | `13700000000` |
| 6 | 枚举别名 | `M` / `male` / `女性` | `男` / `女` |
| 7 | 城市别名 | `北京市` / `BJ` / `shanghai` | `北京` / `上海` |
| 8 | 日期多格式 | `2023/1/5` / `20230106` / `2023年1月7日` | `2023-01-05` |
| 9 | 金额单位 | `1.2万` / `￥5000` / `$100` | `12000` / `5000` / `100` |
| 10 | 异常值 | 年龄 `-5` / `150`，金额 `-200` | 置空 |
| 11 | 重复记录 | 完全重复的一行 | 去重 |
| 12 | 邮箱大写 | `ZHANGSAN@EXAMPLE.COM` | `zhangsan@example.com` |

---

## 📁 项目结构

```
data-standard-agent/
├── main.py                       # CLI 入口（typer + rich）
├── pyproject.toml                # 项目元数据与依赖
├── requirements.txt
├── .env.example                  # LLM 配置模板
├── src/
│   ├── standards/                # 数据标准契约
│   │   ├── models.py             # 元模型：FieldStandard / DatasetStandard / 质量报告
│   │   ├── builtin.py            # 内置标准（客户/商品主数据）
│   │   └── registry.py           # 标准注册表（支持 JSON 扩展）
│   ├── agents/                   # 多 Agent 实现
│   │   ├── profiling_agent.py    # 画像与质量诊断
│   │   ├── cleaning_agent.py     # 清洗与标准化（规则 + LLM）
│   │   └── pipeline.py           # 端到端编排
│   ├── tools/data_tools.py       # 清洗原子工具 + LangChain Tool 包装
│   └── core/                     # LLM 工厂 / 事件日志 / 状态
├── examples/                     # 演示数据 + 编程式示例
├── tests/                        # 单元测试
├── docs/                         # 架构与参赛文档
└── data/output/                  # 治理结果输出
```

---

## 🧪 运行测试

```bash
python -m pytest tests/ -v
```

5 个单元测试覆盖：枚举别名、手机号清洗、日期解析、金额单位换算、端到端质量提升。

---

## 📄 License

MIT © Data Governance Team
