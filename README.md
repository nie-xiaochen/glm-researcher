# GPT-Researcher Rebuild — Evidence-Verified Multi-Agent Research

基于 **GPT-Researcher、LangGraph、GLM-5.1 与 Tavily** 的多 Agent 研究工作流实验项目，重点探索自动研究报告的**事实检查、公开来源证据核验、自动修订与安全发布**。

> **版本：V1.1.16** · 已记录一次真实 API 端到端运行：首次证据核验未完全通过，自动修订后再次核验通过，并生成 Markdown 报告和引用追踪文件。

## 项目目标

传统自动研究流程容易出现：报告语句缺乏具体证据、引用来源无法提取正文、修改报告后未重新审核等问题。本项目在研究与撰写流程后增加独立核验环节，并在必要时触发有限次数的修订，避免在证据不足时直接发布。

## 工作流程

```mermaid
flowchart TD
    A[Tavily 检索与研究] --> B[Writer 撰写报告]
    B --> C[Fact Checker 事实检查]
    C --> D[Evidence Verifier 证据核验]
    D -->|全部被检查的声明获得支持| E[Publisher 发布]
    D -->|证据不足且还有修订额度| F[Plain-text Revision Writer]
    F --> C
    D -->|超过修订额度| G[停止发布]
    E --> H[Markdown 报告 + citation_trace.json]
```

### 关键机制

- **真实检索与生成**：使用 Tavily 搜索，GLM-5.1 经 OpenAI 兼容接口提供模型能力。
- **独立证据核验**：读取引用网页，检查具体声明是否具有对应的可验证文本证据；证据不足不能直接视为通过。
- **相关证据片段提取**：在有长度限制的来源文本中选择相关片段，提高长文档中的证据可见性。
- **文档来源适配**：针对部分 GitHub、LangChain 官方文档和 KodeKloud 页面提供 Markdown 文本获取能力，同时保留下载量限制和安全检查。
- **纯文本修订与重新审核**：需要修订时分别更新报告部分内容，废弃此前审核状态，再次执行事实检查与证据核验。
- **受控发布**：只有最终检查满足条件才允许 Publisher 写出报告和引用追踪文件；修订耗尽时停止发布。

## V1.1.16 真实实验结果

一次真实端到端运行的日志显示以下结果：

| 指标 | 观察结果 |
|---|---|
| 研究主题 | LangGraph `add_conditional_edges` 条件路由 |
| 首次 Fact Checker | Draft accepted |
| 第一次 Evidence Verifier | `needs_revision`，4 条中 3 条 `supported`、1 条 `insufficient_evidence` |
| 自动修订 | 1 轮，3 次纯文本模型调用 |
| 第二次 Fact Checker | Draft accepted |
| 第二次 Evidence Verifier | `pass`，检查的 4 条均为 `supported` |
| Publisher | 已执行发布 |
| 输出 | Markdown 报告及 `citation_trace.json` |

**验证边界：** 上表的 **4/4** 仅指该次运行中被选中检查的四条声明，**不代表报告中每一句话都经过独立核验**。报告质量和引用可靠性仍需人工审阅。若 `experiments/v1116/run_summary.json` 中没有记录退出码，不能仅凭上述日志断言进程最终退出码为 0。

### 实验文件

- [`experiments/v1116/report.md`](experiments/v1116/report.md)：实际生成的研究报告。
- [`experiments/v1116/citation_trace.json`](experiments/v1116/citation_trace.json)：引用追踪结果。
- [`experiments/v1116/run_summary.json`](experiments/v1116/run_summary.json)：从真实运行日志提取的阶段摘要。
- [`experiments/v1116/verification.md`](experiments/v1116/verification.md)：证据核验范围与发布说明。
- [`EXPERIMENTS.md`](EXPERIMENTS.md)：实验归档记录。
- [`PUBLICATION_CHECKLIST.md`](PUBLICATION_CHECKLIST.md)：发布前检查事项。

## 主要代码目录

- `gpt_researcher/`：研究引擎及其相关模块。
- `multi_agents/`：多 Agent 研究流程、编排以及事实检查 / 证据核验相关组件。
- `tests/`：仓库内的测试文件（若存在）。

具体文件和模块以当前公开快照为准。

## 环境与复现说明

本次实测运行于 AutoDL Python/Conda 环境，使用了自行配置的 GLM-5.1 与 Tavily API Key。复现实验需要：

1. 建立与项目依赖相匹配的 Python 环境，并安装仓库所需依赖。
2. 在**本地环境变量**中配置 `OPENAI_API_KEY`、`TAVILY_API_KEY` 和 `OPENAI_BASE_URL`，不要把真实密钥提交至 GitHub。
3. 配置可用的任务文件；如果仓库包含 `multi_agents/task.example.json`，可在本地复制为 `multi_agents/task.json` 后修改。
4. 按仓库实际提供的入口运行离线测试，再执行真实 API 流程。真实调用可能产生费用。

```bash
export OPENAI_BASE_URL="https://www.autodl.art/api/v1"
# 仅为变量名称示例；请在本地安全配置密钥，不要公开真实值。
# OPENAI_API_KEY 和 TAVILY_API_KEY 应在实际运行会话中存在。
```

**复现限制：** 本次端到端实验所用的临时启动程序位于 `/tmp/run_gptr_v10_live.py`，归档脚本默认不将它加入公开仓库。因此，**当前公开快照不保证已经具备一条可直接复现该次完整运行的启动命令**。正式宣称“完全可复现”之前，应清理并审查启动程序，将受支持的入口、依赖版本、任务样例及明确的测试命令加入仓库。

## 安全与发布注意事项

- 不提交 API Key、`.env`、私有运行日志、个人配置或凭据。
- 公开实验只应包含已经过审查的脱敏材料。
- 项目使用了上游 GPT-Researcher 相关内容；公开发布前需核对**上游许可证、原始声明及署名要求**。本 README 不代替许可证。
- 网页检索和 LLM 生成的结果可能存在错误。证据核验通过不表示对所有事实提供保证。

## Project summary (English)

This repository explores an evidence-verified research workflow using GPT-Researcher, LangGraph, GLM-5.1, and Tavily. In one recorded live run, the first evidence check identified one insufficiently supported claim among four checked claims. A text revision and independent re-check led to four supported checked claims, followed by report publication and citation-trace generation. **These results apply to the sampled claims, not every sentence in the report.**

---

*Research prototype / experimental release V1.1.16. Review licensing, security, and reproducibility before publishing publicly.*
