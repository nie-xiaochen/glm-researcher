# 使用指南

## 环境配置

在项目根目录执行，推荐 Python 3.12：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Windows CMD 使用 `.venv\Scripts\activate.bat` 激活环境，用 `copy .env.example .env` 复制配置。

| 环境变量 | 用途 |
| --- | --- |
| `OPENAI_BASE_URL` | OpenAI 兼容的模型服务地址 |
| `OPENAI_API_KEY` | 模型服务密钥 |
| `TAVILY_API_KEY` | Tavily 检索密钥 |
| `FAST_LLM` / `SMART_LLM` / `STRATEGIC_LLM` | `provider:model` 格式的模型名称 |
| `CONTEXT_FILTER` | 上下文筛选方式；示例使用 `keyword` |
| `RETRIEVER` | 检索服务；默认 `tavily` |
| `SMART_TOKEN_LIMIT` | 报告与审核模型输出上限 |

将接口地址和模型名称调整为服务实际支持的值。不要提交 `.env` 或密钥。

## 研究任务

直接修改示例的副本：

```bash
cp multi_agents/task.example.json multi_agents/task.json
python -m multi_agents.main
```

或通过 `--task` 指定 JSON 文件，通过 `--query` 覆盖研究主题。`STRATEGIC_LLM` 可覆盖任务中的 `model`。未指定任务文件时，优先使用 `multi_agents/task.json`，否则使用示例。

| 任务字段 | 含义 |
| --- | --- |
| `query` | 研究主题 |
| `model` | 多 Agent 使用的模型 |
| `max_sections` | 最大章节数 |
| `max_plan_revisions` | 规划修订上限 |
| `max_draft_revisions` | 章节草稿修订上限 |
| `max_fact_check_revisions` | 最终报告事实与证据修订上限 |
| `include_human_feedback` | 是否启用人工规划反馈 |
| `source` | `web` 或 `local`，本地文档路径由 `DOC_PATH` 配置 |
| `follow_guidelines` / `guidelines` | 是否执行报告撰写要求及其内容 |
| `publish_formats` | 输出格式，必须启用 `markdown` |
| `verbose` | 详细日志开关 |

默认使用网页研究与 Markdown 输出。发布门禁要求事实审核、证据审核及引用记录一致；修订额度耗尽会停止发布。模型和检索调用可能产生费用。证据核验仅覆盖抽样声明，重要报告应人工审阅。

## 可选扩展

```bash
pip install -e ".[pdf]"       # PDF 输出（需系统渲染依赖）
pip install -e ".[mcp]"       # MCP 检索
pip install -e ".[providers]" # 其他模型提供商
pip install -e ".[browser]"   # 浏览器抓取与扩展搜索
```

如需 DOCX 或 PDF，在任务的 `publish_formats` 中设置相应字段为 `true`，保留 `markdown: true`。引用追踪与 Markdown 一同发布；其他格式是可选输出。

## 程序化调用

```python
import asyncio
from multi_agents.main import run_research_task

asyncio.run(run_research_task("How does LangGraph conditional routing work?"))
```

## 输出和实验

每次运行在 `outputs/` 中创建独立目录，生成 Markdown 和 `citation_trace.json`。`experiments/` 包含示例研究报告及对应的原始引用追踪记录。

## 测试

```bash
python -m unittest discover -s tests -v
```
