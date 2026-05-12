# Vision

Agent Reliability Harness turns agent failures into repeatable engineering assets.

The project is not trying to replace observability platforms, benchmark suites, or prompt testing frameworks. It sits between them:

```text
observability traces -> Agent Reliability Harness -> regression tests
benchmark failures   -> Agent Reliability Harness -> root-cause reports
production incidents -> Agent Reliability Harness -> scenario packs
```

## What is different

Most agent evaluation starts with a dataset row and ends with a score. This project starts with the run trace:

- What did the agent see?
- Which tools did it call?
- Which arguments did it pass?
- Which state did it mutate?
- Which deterministic expectations failed?

The long-term goal is trace-to-test: import a real failed run, minimize it, freeze the relevant tools, and add it to CI.

## v0.1 boundary

The first release is intentionally small:

- HTTP agents only
- declared mock/replay tools only
- deterministic assertions only
- static local reports only

This avoids three common traps: over-normalizing incompatible agent runtimes, pretending deep stateful systems are easy to replay, and depending on unstable LLM judges for core pass/fail.

