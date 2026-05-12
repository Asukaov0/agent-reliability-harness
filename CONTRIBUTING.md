# Contributing

Thanks for helping make agent failures easier to reproduce.

Good first contributions:

- Add deterministic scorers.
- Add scenario packs.
- Add importer adapters.
- Improve failure analysis messages.
- Add benchmark audit rules.

Before opening a pull request:

```bash
uv sync --extra examples --dev
uv run pytest
uv run ruff check .
```

Keep v0.1 contributions aligned with the current boundary: declared tools, deterministic assertions, and trace envelopes that preserve raw framework payloads.

