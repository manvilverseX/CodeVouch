"""Typed exceptions and stable CLI exit codes for CodeVouch."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Stable exit codes distinguishing verification verdicts from infrastructure errors."""

    SUCCESS = 0
    MISMATCH = 1
    INVALID_CONFIG = 2
    EXECUTION_ERROR = 3
    UNSUPPORTED = 4
    INTERNAL_ERROR = 5


class CodeVouchError(Exception):
    """Base exception for all CodeVouch framework errors."""

    exit_code: ExitCode = ExitCode.INTERNAL_ERROR

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__


class ConfigurationError(CodeVouchError):
    """Raised for invalid configuration, missing input files, or malformed CLI arguments."""

    exit_code: ExitCode = ExitCode.INVALID_CONFIG


class ExecutionError(CodeVouchError):
    """Raised when compilation, runtime execution, or sandbox invocation fails."""

    exit_code: ExitCode = ExitCode.EXECUTION_ERROR


class TimeoutExecutionError(ExecutionError):
    """Raised when compiling or running a program exceeds its configured time limit."""

    exit_code: ExitCode = ExitCode.EXECUTION_ERROR


class UnsupportedProgramError(CodeVouchError):
    """Raised when a language, dialect, or runner mode is not supported."""

    exit_code: ExitCode = ExitCode.UNSUPPORTED


class ProviderError(CodeVouchError):
    """Raised when an AI provider adapter encounters a configuration, auth, or API error."""

    exit_code: ExitCode = ExitCode.EXECUTION_ERROR

    def __init__(
        self,
        message: str,
        *,
        code: str = "PROVIDER_ERROR",
        provider: str = "",
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message, code=code)
        self.provider = provider
        self.retryable = retryable
        self.status_code = status_code
