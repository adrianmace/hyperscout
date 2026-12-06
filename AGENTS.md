# Rules for AI Coding Agents

- For Python work, use Astral’s toolchain wherever possible: uv for environments, dependencies and running commands, ruff for linting and formatting, and ty for type checking. Respect existing repo requirements and call out exceptions.
- You **must** use `uv` for all applicable tasks. This includes adding/removing dependencies, managing the venv, and running the script. **Do not** use `pip`.
- You can call `uv --help` to learn about when it is able to be used.
- Maintain **100% statement and branch coverage** for Python code. Add or update tests for behavior changes and verify coverage with `uv run --locked coverage run -m pytest` followed by `uv run --locked coverage report`.
