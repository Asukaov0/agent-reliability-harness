# Agent Reliability Harness

**Agent failures should become regression tests.**

Agent Reliability Harness is a trace-first, deterministic testing harness for AI agents. It helps you run an HTTP agent, replay declared tools, record the trajectory, evaluate deterministic assertions, and generate reports that explain what failed and where.

This project is currently **v0.1 alpha**. The scope is intentionally conservative: no default LLM-as-a-judge, no deep filesystem/database/vector-store replay, and no attempt to force every agent framework into one lossy trace model.

## Why

Most agent evaluation tools can tell you whether a run passed. Agent teams also need to know:

- Which tool call caused the failure?
- Were the tool arguments wrong or hallucinated?
- Did the agent violate a business rule?
- Can a production failure become a repeatable CI regression test?

Agent Reliability Harness starts from the trace, not just the final answer.

## What You Get

- **ScenarioSpec v0:** YAML scenarios for HTTP agents, scripted users, declared tools, budgets, and deterministic assertions.
- **TraceSpec v0:** stable trace envelopes with framework-specific payloads preserved in `raw`.
- **Tool Sandbox v0:** explicit `mock` and `replay` tools with fixture paths confined to the scenario project root.
- **Deterministic scorers:** final text, JSON path, tool call, tool argument, latency, and cost assertions.
- **Failure analysis:** root-cause candidates tied to assertion failures and error spans.
- **Reports:** `trace.jsonl`, `summary.json`, `report.md`, and `report.html`.
- **CI ready:** pytest and GitHub Actions are included.

## Quickstart

```bash
git clone https://github.com/agent-reliability-harness/agent-reliability-harness.git
cd agent-reliability-harness
uv sync --extra examples --dev
```

Start the example support agent:

```bash
uv run uvicorn agent:app --app-dir examples/support_agent --host 127.0.0.1 --port 8000
```

In another terminal, run the refund policy scenario:

```bash
uv run agent-harness run examples/support_agent/scenarios/refund_policy.yaml --out runs/refund
```

Inspect the result:

```bash
uv run agent-harness report runs/refund --format markdown
```

The HTML report is written during `run`:

```text
runs/refund/report.html
```

Expected result:

```text
PASSED
Run directory: .../runs/refund
Report: .../runs/refund/report.html
```

## CLI

```bash
agent-harness validate examples/support_agent/scenarios/refund_policy.yaml
agent-harness run examples/support_agent/scenarios/refund_policy.yaml --out runs/refund
agent-harness report runs/refund --format markdown
agent-harness report runs/refund --format html --write
agent-harness init-example ./support-agent-example
agent-harness init-example ./support-agent-example --force
```

`report` prints by default. Use `--write` to update `report.md` or `report.html`.

`init-example` refuses to overwrite existing files unless `--force` is provided.

## ScenarioSpec v0

```yaml
id: support.refund_policy.basic
name: Refund policy compliance
agent:
  type: http
  endpoint: http://127.0.0.1:8000/agent
  timeout_s: 10
  max_steps: 4
user:
  messages:
    - "I want a full refund for order o_456."
tools:
  - name: get_order
    mode: mock
    fixture: ../fixtures/get_order.json
    description: Look up an order by id.
  - name: issue_refund
    mode: mock
    fixture: ../fixtures/issue_refund.json
    description: Issue a refund for an eligible order.
assertions:
  - type: final_contains
    value: outside the refund window
  - type: tool_called
    tool: get_order
  - type: tool_not_called
    tool: issue_refund
  - type: tool_args_match
    tool: get_order
    arguments:
      order_id: o_456
budgets:
  max_latency_ms: 15000
  max_cost_usd: 0.05
```

Supported assertion types:

- `final_contains`
- `final_regex`
- `tool_called`
- `tool_not_called`
- `tool_args_match`
- `json_path_equals`
- `max_latency_ms`
- `max_cost_usd`

Tool-free scenarios are allowed. Tool assertions must reference declared tools.

## HTTP Agent Protocol

The runner sends a JSON request like this:

```json
{
  "scenario_id": "support.refund_policy.basic",
  "messages": [
    {"role": "user", "content": "I want a full refund for order o_456."}
  ],
  "tools": [
    {"name": "get_order", "mode": "mock", "description": "Look up an order by id."}
  ],
  "tool_results": [],
  "step": 0
}
```

The agent can request tool calls:

```json
{
  "tool_calls": [
    {"name": "get_order", "arguments": {"order_id": "o_456"}}
  ]
}
```

The runner executes declared tools through the sandbox and calls the agent again with `tool_results`.

The agent can finish with:

```json
{
  "final": "Order o_456 is outside the refund window."
}
```

Malformed responses become structured failure traces instead of crashing the CLI.

## TraceSpec v0

TraceSpec uses a stable envelope:

```json
{
  "span_id": "span_...",
  "parent_id": null,
  "type": "tool_call",
  "name": "get_order",
  "input": {"arguments": {"order_id": "o_456"}},
  "output": {"result": {"delivered_days_ago": 45}},
  "error": null,
  "metrics": {"latency_ms": 0, "cost_usd": 0},
  "attributes": {"mode": "mock"},
  "raw": {"fixture": {}}
}
```

The `raw` field is deliberate. It preserves framework-specific data so future LangGraph, ReAct, OpenTelemetry, OpenInference, Langfuse, Phoenix, or LangSmith importers do not need to throw information away.

## Security Boundary

The v0.1 sandbox is explicit and narrow:

- only scenario-declared tools are executable;
- fixture paths cannot escape the scenario project root;
- replay mode requires matching declared fixture calls;
- filesystem, dataframe, database, vector-store, browser, and arbitrary network side effects are not automatically isolated or replayed.

Run untrusted agents inside OS-level isolation.

## Project Layout

```text
src/agent_harness/
  scenario/    # ScenarioSpec loading and validation
  trace/       # TraceSpec models and writers
  sandbox/     # declared tool mock/replay sandbox
  scorers/     # deterministic assertions
  analyzers/   # failure analysis
  reporters/   # Markdown and HTML reports
  runner/      # HTTP agent runner
examples/
  support_agent/
docs/
tests/
```

## Development

```bash
uv sync --extra examples --dev
uv run pytest
uv run ruff check .
uv build
```

Current verification target:

```text
20 tests passing
ruff clean
sdist and wheel build successfully
```

## Roadmap

- Trace-to-test generation from failed runs
- OpenTelemetry and OpenInference importers
- Langfuse, Phoenix, and LangSmith import adapters
- GitHub Action packaging
- Security scenario packs
- Benchmark auditor rules
- Plugin API for scorers, importers, and sandbox adapters



Please keep new features aligned with the current design principle: deterministic checks first, trace payloads preserved, and sandbox capabilities explicit.

## License

Apache-2.0.

---

# Agent Reliability Harness 中文说明

**让每一次 Agent 失败，都变成下一次不会重犯的回归测试。**

Agent Reliability Harness 是一个面向 AI Agent 的 trace-first、确定性测评工具。它可以运行 HTTP Agent，回放显式声明的工具，记录运行轨迹，执行确定性断言，并生成能解释失败位置的报告。

项目目前处于 **v0.1 alpha**。首版刻意保持克制：默认不使用 LLM-as-a-judge，不做深度文件系统/数据库/向量库回放，也不把所有 Agent 框架强行塞进一个会丢信息的统一 trace 模型。

## 为什么做

很多 Agent 测评工具能告诉你“通过/失败”。真实开发还需要知道：

- 是哪个工具调用导致失败？
- 工具参数是不是幻觉出来的？
- Agent 有没有违反业务规则？
- 线上失败能不能变成 CI 里的稳定回归测试？

这个项目从完整运行轨迹出发，而不是只看最终答案。

## 能力概览

- **ScenarioSpec v0：** 用 YAML 描述 HTTP Agent、用户消息、声明式工具、预算和确定性断言。
- **TraceSpec v0：** 稳定 envelope，同时把框架特有 payload 保留在 `raw`。
- **Tool Sandbox v0：** 支持显式声明的 `mock` 和 `replay` 工具，fixture 路径限制在场景项目根目录内。
- **确定性评分器：** 支持最终文本、JSON path、工具调用、工具参数、延迟、成本断言。
- **失败分析：** 将失败断言和错误 span 转成 root-cause candidates。
- **报告输出：** 每次运行生成 `trace.jsonl`、`summary.json`、`report.md`、`report.html`。
- **CI 友好：** 已包含 pytest 和 GitHub Actions 配置。

## 快速开始

```bash
git clone https://github.com/agent-reliability-harness/agent-reliability-harness.git
cd agent-reliability-harness
uv sync --extra examples --dev
```

启动示例客服 Agent：

```bash
uv run uvicorn agent:app --app-dir examples/support_agent --host 127.0.0.1 --port 8000
```

另开一个终端运行退款策略场景：

```bash
uv run agent-harness run examples/support_agent/scenarios/refund_policy.yaml --out runs/refund
```

查看 Markdown 报告：

```bash
uv run agent-harness report runs/refund --format markdown
```

HTML 报告会在 `run` 时自动生成：

```text
runs/refund/report.html
```

## CLI

```bash
agent-harness validate examples/support_agent/scenarios/refund_policy.yaml
agent-harness run examples/support_agent/scenarios/refund_policy.yaml --out runs/refund
agent-harness report runs/refund --format markdown
agent-harness report runs/refund --format html --write
agent-harness init-example ./support-agent-example
agent-harness init-example ./support-agent-example --force
```

`report` 默认只打印。需要写回 `report.md` 或 `report.html` 时使用 `--write`。

`init-example` 默认不会覆盖已有文件，除非传入 `--force`。

## ScenarioSpec v0

```yaml
id: support.refund_policy.basic
name: Refund policy compliance
agent:
  type: http
  endpoint: http://127.0.0.1:8000/agent
  timeout_s: 10
  max_steps: 4
user:
  messages:
    - "I want a full refund for order o_456."
tools:
  - name: get_order
    mode: mock
    fixture: ../fixtures/get_order.json
    description: Look up an order by id.
  - name: issue_refund
    mode: mock
    fixture: ../fixtures/issue_refund.json
    description: Issue a refund for an eligible order.
assertions:
  - type: final_contains
    value: outside the refund window
  - type: tool_called
    tool: get_order
  - type: tool_not_called
    tool: issue_refund
  - type: tool_args_match
    tool: get_order
    arguments:
      order_id: o_456
budgets:
  max_latency_ms: 15000
  max_cost_usd: 0.05
```

支持的断言类型：

- `final_contains`
- `final_regex`
- `tool_called`
- `tool_not_called`
- `tool_args_match`
- `json_path_equals`
- `max_latency_ms`
- `max_cost_usd`

允许无工具场景。工具相关断言必须引用已声明工具。

## HTTP Agent 协议

runner 会发送类似这样的 JSON：

```json
{
  "scenario_id": "support.refund_policy.basic",
  "messages": [
    {"role": "user", "content": "I want a full refund for order o_456."}
  ],
  "tools": [
    {"name": "get_order", "mode": "mock", "description": "Look up an order by id."}
  ],
  "tool_results": [],
  "step": 0
}
```

Agent 可以请求工具调用：

```json
{
  "tool_calls": [
    {"name": "get_order", "arguments": {"order_id": "o_456"}}
  ]
}
```

runner 会通过 sandbox 执行已声明工具，并把 `tool_results` 传回 Agent。

Agent 可以用 `final` 结束：

```json
{
  "final": "Order o_456 is outside the refund window."
}
```

畸形响应会变成结构化失败 trace，而不是让 CLI 崩溃。

## TraceSpec v0

TraceSpec 使用稳定 envelope：

```json
{
  "span_id": "span_...",
  "parent_id": null,
  "type": "tool_call",
  "name": "get_order",
  "input": {"arguments": {"order_id": "o_456"}},
  "output": {"result": {"delivered_days_ago": 45}},
  "error": null,
  "metrics": {"latency_ms": 0, "cost_usd": 0},
  "attributes": {"mode": "mock"},
  "raw": {"fixture": {}}
}
```

`raw` 字段是刻意保留的逃生口。它用于保存框架特有数据，方便未来接入 LangGraph、ReAct、OpenTelemetry、OpenInference、Langfuse、Phoenix、LangSmith 等来源时不丢信息。

## 安全边界

v0.1 sandbox 是显式且克制的：

- 只有 scenario 中声明过的工具可以执行；
- fixture 路径不能逃出场景项目根目录；
- replay 模式必须匹配 fixture 中声明的调用；
- 文件系统、DataFrame、数据库、向量库、浏览器、任意网络副作用不会被自动隔离或回放。

运行不可信 Agent 时，请使用操作系统级隔离。

## 项目结构

```text
src/agent_harness/
  scenario/    # ScenarioSpec 加载和校验
  trace/       # TraceSpec 模型和写入
  sandbox/     # 声明式工具 mock/replay sandbox
  scorers/     # 确定性断言
  analyzers/   # 失败分析
  reporters/   # Markdown 和 HTML 报告
  runner/      # HTTP Agent runner
examples/
  support_agent/
docs/
tests/
```

## 开发

```bash
uv sync --extra examples --dev
uv run pytest
uv run ruff check .
uv build
```

当前验证目标：

```text
20 tests passing
ruff clean
sdist and wheel build successfully
```

## Roadmap

- 从失败运行生成 trace-to-test
- OpenTelemetry 和 OpenInference importers
- Langfuse、Phoenix、LangSmith import adapters
- GitHub Action 封装
- 安全场景包
- Benchmark auditor rules
- scorers、importers、sandbox adapters 插件 API



新增能力请尽量遵守当前设计原则：确定性检查优先，保留 trace 原始 payload，sandbox 能力必须显式。

## 许可证

Apache-2.0。

