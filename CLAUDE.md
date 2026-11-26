# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

This is a **brand-new, empty repository** (no commits yet, no tracked files). The only
artifacts present are IDE/tooling scaffolding, not application code:

- `.idea/` — PyCharm project. Configured for Python, with an intended entry point at
  `main.py` (that file does not exist yet).
- `.venv/` — Python virtual environment. Contains only `pip`; no project dependencies
  are installed.
- Git remote: `origin` → `https://github.com/Lucas-lzy/fast-harness.git`.

## Environment

- Platform: Windows (Git Bash is the available shell).
- Language: Python. Use the project venv: `.venv/Scripts/python.exe`.
- There is no build system, linter, dependency manifest, or test suite configured yet.
