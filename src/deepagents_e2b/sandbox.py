"""E2B sandbox backend for Deep Agents."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol, cast

if TYPE_CHECKING:
    from e2b.connection_config import ApiParams
    from typing_extensions import Unpack

from deepagents.backends.protocol import (
    ExecuteResponse,
    FileDownloadResponse,
    FileUploadResponse,
)
from deepagents.backends.sandbox import BaseSandbox


class _CommandResult(Protocol):
    """Subset of E2B command result fields used by this adapter."""

    stdout: str | None
    stderr: str | None
    exit_code: int | None


class _Commands(Protocol):
    """Subset of E2B commands API used by this adapter."""

    def run(
        self,
        cmd: str,
        *,
        cwd: str | None = None,
        timeout: float | None = None,
    ) -> _CommandResult:
        raise NotImplementedError


class _Files(Protocol):
    """Subset of E2B filesystem API used by this adapter."""

    def write(self, path: str, data: bytes | str) -> object:
        raise NotImplementedError

    def read(self, path: str, *, format: Literal["bytes"]) -> bytes | bytearray:
        raise NotImplementedError


class _Sandbox(Protocol):
    """Subset of E2B Sandbox used by this adapter."""

    @property
    def commands(self) -> _Commands:
        """Return the E2B commands API."""
        raise NotImplementedError

    @property
    def files(self) -> _Files:
        """Return the E2B filesystem API."""
        raise NotImplementedError


class E2BSandbox(BaseSandbox):
    """Deep Agents sandbox backend backed by an E2B sandbox.

    This is a thin adapter around E2B's Python SDK. It intentionally does not
    own sandbox lifecycle beyond the convenience `create` constructor; callers
    remain responsible for closing or killing the underlying E2B sandbox.
    """

    def __init__(
        self,
        *,
        sandbox: object,
        cwd: str = "/home/user",
        timeout: int = 30 * 60,
    ) -> None:
        """Wrap an existing E2B sandbox.

        Args:
            sandbox: E2B sandbox instance or compatible object.
            cwd: Working directory for commands executed through `execute`.
            timeout: Default command timeout in seconds.

        """
        super().__init__()
        self._sandbox = cast("_Sandbox", sandbox)
        self._cwd = cwd
        self._timeout = timeout

    @classmethod
    def create(
        cls,
        *,
        cwd: str = "/home/user",
        timeout: int = 30 * 60,
        **kwargs: Unpack[ApiParams],
    ) -> E2BSandbox:
        """Create an E2B sandbox and wrap it in the Deep Agents backend.

        Args:
            cwd: Working directory for commands executed through `execute`.
            timeout: Default command timeout in seconds.
            **kwargs: Keyword arguments forwarded to `e2b.Sandbox.create`.

        Returns:
            E2B-backed Deep Agents sandbox backend.

        """
        from e2b import Sandbox

        return cls(sandbox=Sandbox.create(**kwargs), cwd=cwd, timeout=timeout)

    @property
    def id(self) -> str:
        """Return the underlying E2B sandbox identifier."""
        for attr in ("sandbox_id", "id"):
            value = getattr(self._sandbox, attr, None)
            if value:
                return str(value)
        return "e2b-sandbox"

    def execute(self, command: str) -> ExecuteResponse:
        """Execute a shell command inside the E2B sandbox."""
        result = self._sandbox.commands.run(
            command,
            cwd=self._cwd,
            timeout=self._timeout,
        )
        output = result.stdout or ""
        if result.stderr:
            output = f"{output}\n{result.stderr}" if output else result.stderr

        return ExecuteResponse(
            output=output,
            exit_code=result.exit_code,
            truncated=False,
        )

    def upload_files(self, files: list[tuple[str, bytes]]) -> list[FileUploadResponse]:
        """Upload files into the E2B sandbox."""
        responses: list[FileUploadResponse] = []
        for path, content in files:
            if not path.startswith("/"):
                responses.append(FileUploadResponse(path=path, error="invalid_path"))
                continue
            self._sandbox.files.write(path, content)
            responses.append(FileUploadResponse(path=path, error=None))
        return responses

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        """Download files from the E2B sandbox."""
        responses: list[FileDownloadResponse] = []
        for path in paths:
            if not path.startswith("/"):
                responses.append(
                    FileDownloadResponse(path=path, content=None, error="invalid_path")
                )
                continue
            try:
                content = self._sandbox.files.read(path, format="bytes")
            except FileNotFoundError:
                responses.append(
                    FileDownloadResponse(
                        path=path,
                        content=None,
                        error="file_not_found",
                    )
                )
                continue
            except Exception as exc:
                if _is_missing_file_error(exc):
                    responses.append(
                        FileDownloadResponse(
                            path=path,
                            content=None,
                            error="file_not_found",
                        )
                    )
                    continue
                raise
            responses.append(
                FileDownloadResponse(path=path, content=bytes(content), error=None)
            )
        return responses


def _is_missing_file_error(exc: Exception) -> bool:
    """Return whether an E2B exception looks like a missing file."""
    text = str(exc).lower()
    return "not found" in text or "no such file" in text
