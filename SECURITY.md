# Security Policy

Agent Reliability Harness runs untrusted agent outputs and tool-call requests during tests. Treat scenarios, fixtures, and agent endpoints as code-adjacent inputs.

## Supported versions

Only the latest minor release is supported during the v0.x phase.

## Reporting a vulnerability

Please open a private security advisory on GitHub or contact the maintainers listed in the repository metadata.

## v0.1 sandbox boundary

The v0.1 Tool Sandbox only serves tools explicitly declared in a ScenarioSpec. It does not isolate arbitrary local filesystem writes, Pandas mutations, databases, vector stores, browsers, or external services.

Use OS-level isolation for untrusted agents.

