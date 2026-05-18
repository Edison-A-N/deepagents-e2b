"""Run a command directly through the E2B-backed Deep Agents backend."""

import os

from deepagents_e2b import E2BSandbox


def main() -> None:
    """Create an E2B sandbox, execute one command, and clean it up."""
    if not os.getenv("E2B_API_KEY"):
        msg = "Set E2B_API_KEY before running this example."
        raise RuntimeError(msg)

    backend = E2BSandbox.create()
    sandbox = backend._sandbox  # example cleanup for wrapped SDK object
    try:
        result = backend.execute("python --version")
        print(result.output)
    finally:
        kill = getattr(sandbox, "kill", None)
        if callable(kill):
            kill()


if __name__ == "__main__":
    main()
