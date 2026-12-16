# GLM Researcher

基于 GPT-Researcher、LangGraph、GLM-5.1 和 Tavily 的多 Agent 深度研究系统，面向具有来源引用和证据追踪的研究报告生成。

## 核心功能

- **多 Agent 协作**：研究规划、并行检索、章节撰写和报告汇总。
- **事实检查与证据核验**：对选取的关键声明独立抓取公开来源，检查引用文本是否支持结论。
- **自动修订**：分段纯文本修订，保留章节结构，限制修订次数并重新审核。
- **发布门禁**：审核与证据核验通过后生成 Markdown 报告和引用追踪 JSON。
- **可扩展检索**：Tavily 网页搜索、关键词上下文筛选及可选 MCP 集成。

## 工作流程

```mermaid
flowchart TD
    A[初始检索] --> B[规划与并行研究]
    B --> C[Writer 报告撰写]
    C --> D[Fact Checker 事实检查]
    D -->|通过| E[Evidence Verifier 证据核验]
    D -->|需要修订| F[分段文本修订]
    E -->|通过| G[Visualizer / Publisher]
    E -->|需要修订| F
    F -->|修订额度内| D
    F -->|超过修订额度| H[停止发布]
    G --> I[Markdown + Citation Trace]
```

## 快速开始

需要 Python 3.12+，以及 OpenAI 兼容的 GLM 接口和 Tavily API。

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

在 `.env` 中配置 `OPENAI_API_KEY`、`TAVILY_API_KEY`、接口地址和模型名称，然后运行：

```bash
python -m multi_agents.main --task multi_agents/task.example.json
```

自定义研究主题：

```bash
python -m multi_agents.main --query "How does conditional routing work in LangGraph?"
```

报告默认输出至 `outputs/run_<id>_<topic>/`。更多配置见[使用指南](docs/usage.md)和 [MCP 集成](docs/mcp.md)。

## 实验结果

研究主题：LangGraph Agent 工作流的条件路由。

| 阶段 | 结果 |
| --- | --- |
| 首次事实检查 | 通过 |
| 首次证据核验 | 3/4 条声明获得支持 |
| 自动修订 | 1 轮，3 次文本模型调用 |
| 再次事实检查 | 通过 |
| 再次证据核验 | 4/4 条声明获得支持 |
| 输出 | Markdown 报告与引用追踪 |

上述比例仅对应该次实验抽取的四条声明，不代表整篇报告的事实准确率。

[研究报告](experiments/report.md) · [引用追踪](experiments/citation_trace.json)

## 项目结构

```text
glm-researcher/
├── gpt_researcher/        # 研究引擎、检索和上下文处理
├── multi_agents/          # LangGraph 编排及审核、修订、发布
│   ├── agents/
│   ├── memory/
│   ├── main.py
│   └── task.example.json
├── experiments/           # 研究报告及引用追踪
├── docs/                  # 使用与扩展文档
├── tests/                 # 审核、修订和配置测试
├── .env.example
├── pyproject.toml
└── requirements.txt
```

## 测试

```bash
python -m unittest discover -s tests -v
```

## 许可证

[Apache License 2.0](LICENSE)。项目基于 [GPT-Researcher](https://github.com/assafelovic/gpt-researcher) 进行扩展，保留上游署名及许可证文件。
