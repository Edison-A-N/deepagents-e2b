"""Use E2B as the backend for a Deep Agents agent."""

import os

from deepagents import create_deep_agent

from deepagents_e2b import E2BSandbox


def main() -> None:
    """Run a minimal Deep Agents task inside an E2B sandbox."""
    if not os.getenv("E2B_API_KEY"):
        msg = "Set E2B_API_KEY before running this example."
        raise RuntimeError(msg)

    backend = E2BSandbox.create()
    sandbox = backend._sandbox  # example cleanup for wrapped SDK object
    try:
        agent = create_deep_agent(
            model="anthropic:claude-sonnet-4-5",
            backend=backend,
            system_prompt=(
                "You are a coding assistant. Use the sandbox filesystem and shell "
                "to create and run code under /home/user."
            ),
        )
        result = agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": "Create /home/user/hello.py and run it.",
                    }
                ]
            }
        )
        print(result["messages"][-1].content)
    finally:
        kill = getattr(sandbox, "kill", None)
        if callable(kill):
            kill()


if __name__ == "__main__":
    main()
