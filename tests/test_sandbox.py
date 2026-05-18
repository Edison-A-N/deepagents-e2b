"""Tests for the E2B Deep Agents sandbox adapter."""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from deepagents_e2b import E2BSandbox


@dataclass
class FakeCommandResult:
    stdout: str | None = None
    stderr: str | None = None
    exit_code: int | None = 0


@dataclass
class FakeCommands:
    result: FakeCommandResult = field(default_factory=FakeCommandResult)
    calls: list[tuple[str, str | None, float | None]] = field(default_factory=list)

    def run(
        self,
        cmd: str,
        *,
        cwd: str | None = None,
        timeout: float | None = None,
    ) -> FakeCommandResult:
        self.calls.append((cmd, cwd, timeout))
        return self.result


class FakeFiles:
    def __init__(self) -> None:
        self.data: dict[str, bytes] = {}

    def write(self, path: str, data: bytes | str) -> object:
        if isinstance(data, str):
            data = data.encode()
        self.data[path] = data
        return object()

    def read(self, path: str, *, format: str) -> bytes:
        if format != "bytes":
            msg = "fake only supports bytes reads"
            raise ValueError(msg)
        try:
            return self.data[path]
        except KeyError as exc:
            msg = f"file not found: {path}"
            raise RuntimeError(msg) from exc


@dataclass
class FakeSandbox:
    sandbox_id: str = "sandbox_123"
    commands: FakeCommands = field(default_factory=FakeCommands)
    files: FakeFiles = field(default_factory=FakeFiles)


def test_execute_combines_stdout_and_stderr() -> None:
    sandbox = FakeSandbox()
    sandbox.commands.result = FakeCommandResult(
        stdout="hello",
        stderr="warning",
        exit_code=3,
    )
    backend = E2BSandbox(sandbox=sandbox, cwd="/workspace", timeout=10)

    result = backend.execute("echo hello")

    assert result.output == "hello\nwarning"
    assert result.exit_code == 3
    assert result.truncated is False
    assert sandbox.commands.calls == [("echo hello", "/workspace", 10)]


def test_upload_files_writes_each_absolute_path() -> None:
    sandbox = FakeSandbox()
    backend = E2BSandbox(sandbox=sandbox)

    responses = backend.upload_files(
        [("/home/user/a.txt", b"alpha"), ("relative.txt", b"beta")]
    )

    assert sandbox.files.data == {"/home/user/a.txt": b"alpha"}
    assert responses[0].path == "/home/user/a.txt"
    assert responses[0].error is None
    assert responses[1].path == "relative.txt"
    assert responses[1].error == "invalid_path"


def test_download_files_reads_bytes_and_maps_missing_files() -> None:
    sandbox = FakeSandbox()
    _ = sandbox.files.write("/home/user/a.txt", b"alpha")
    backend = E2BSandbox(sandbox=sandbox)

    responses = backend.download_files(
        ["/home/user/a.txt", "/home/user/missing.txt", "relative.txt"]
    )

    assert responses[0].content == b"alpha"
    assert responses[0].error is None
    assert responses[1].content is None
    assert responses[1].error == "file_not_found"
    assert responses[2].content is None
    assert responses[2].error == "invalid_path"


def test_id_uses_sandbox_id_then_fallback() -> None:
    sandbox = FakeSandbox(sandbox_id="sandbox_abc")
    assert E2BSandbox(sandbox=sandbox).id == "sandbox_abc"

    class NoIdSandbox:
        commands = FakeCommands()
        files = FakeFiles()

    assert E2BSandbox(sandbox=NoIdSandbox()).id == "e2b-sandbox"


def test_download_reraises_unknown_errors() -> None:
    class BrokenFiles(FakeFiles):
        def read(self, path: str, *, format: str) -> bytes:
            msg = "permission denied"
            raise RuntimeError(msg)

    sandbox = FakeSandbox()
    sandbox.files = BrokenFiles()
    backend = E2BSandbox(sandbox=sandbox)

    with pytest.raises(RuntimeError, match="permission denied"):
        backend.download_files(["/home/user/a.txt"])
