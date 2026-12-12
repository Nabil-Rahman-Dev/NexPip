# Contributing to NexPip

Thanks for your interest in NexPip!

## Development setup

    git clone https://github.com/Nabil-Rahman-Dev/NexPip.git
    cd NexPip
    python -m venv .venv
    source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -e ".[dev]"
    pytest -q

## Guidelines

- Use type hints and docstrings; follow PEP 8.
- Add tests for every change; do not claim a feature works unless tested.
- Keep dependencies minimal and validate all external input.
- Never commit secrets.
- Open an issue before starting large changes.

## Pull requests

1. Fork and create a topic branch.
2. Make sure `pytest -q` passes.
3. Update `CHANGELOG.md` for user-visible changes.
4. Open a pull request describing what and why.
