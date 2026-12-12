"""Typed errors with stable process exit codes.

Exit codes are part of the operator contract and are asserted by the tests:

  0  success / verification PASS
  1  verification FAIL or a failed operation
  2  usage / argument validation error
  3  conflict: the temporary instance already exists (idempotency guard), or
     the pre-start bastion whitelist gate refused to start the instance
     (nothing was created / the broken instance was removed)
  4  backend / connection error
  5  whitelist policy violation
"""

from __future__ import annotations


class RestoreError(Exception):
    """Base class carrying a machine readable code and a process exit code."""

    exit_code = 1
    code = "error"

    def __init__(self, message: str, *, code: str | None = None,
                 exit_code: int | None = None, details: dict | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if exit_code is not None:
            self.exit_code = exit_code
        self.details = details or {}

    def as_dict(self) -> dict:
        return {"error": self.code, "message": self.message, "details": self.details}


class UsageError(RestoreError):
    exit_code = 2
    code = "usage"


class InstanceConflict(RestoreError):
    exit_code = 3
    code = "instance_exists"


class BackendError(RestoreError):
    exit_code = 4
    code = "backend_error"


class WhitelistGateError(RestoreError):
    """The pre-start bastion gate refused the instance; nothing is left running."""

    exit_code = 3
    code = "whitelist_gate_refused"


class WhitelistError(RestoreError):
    exit_code = 5
    code = "whitelist_denied"


class VerificationError(RestoreError):
    exit_code = 1
    code = "verification_failed"
