# deepagents-e2b

A thin E2B sandbox backend for [Deep Agents](https://github.com/langchain-ai/deepagents).

This is not an official E2B, LangChain, or Deep Agents package. It is a small adapter that lets Deep Agents use an E2B sandbox as its filesystem and shell execution backend.

## Install

```bash
pip install -e .
```

For regular usage, you also need an E2B API key:

```bash
export E2B_API_KEY="..."
```

## Basic Usage

```python
from deepagents import create_deep_agent
from deepagents_e2b import E2BSandbox

backend = E2BSandbox.create()
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-5",
    backend=backend,
)

result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "Create /home/user/hello.py and run it with python.",
            }
        ]
    }
)
print(result["messages"][-1].content)
```

## Wrap an Existing E2B Sandbox

```python
from e2b import Sandbox
from deepagents_e2b import E2BSandbox

sandbox = Sandbox.create()
backend = E2BSandbox(sandbox=sandbox)

try:
    result = backend.execute("echo hello")
    print(result.output)
finally:
    sandbox.kill()
```

## What This Implements

`E2BSandbox` subclasses `deepagents.backends.sandbox.BaseSandbox` and implements:

- `id`
- `execute(command)` via `sandbox.commands.run(...)`
- `upload_files(files)` via `sandbox.files.write(...)`
- `download_files(paths)` via `sandbox.files.read(..., format="bytes")`

Deep Agents' inherited file operations (`read`, `write`, `edit`, `ls`, `glob`, `grep`) are provided by `BaseSandbox`.

## What This Does Not Implement

- No Deep Agents CLI `--sandbox e2b` integration.
- No sandbox pooling or reconnect logic.
- No claim of official support from E2B or LangChain.

If you need CLI support, add provider wiring separately after validating the SDK backend in your environment.

## Development

```bash
uv run --group test pytest
uv run --group test ruff check .
```

Tests use fake E2B objects and do not require E2B credentials.
