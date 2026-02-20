class SandboxifyError(Exception):
    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class BadRequestError(SandboxifyError):
    status_code = 400


class NotFoundError(SandboxifyError):
    status_code = 404


class ConflictError(SandboxifyError):
    status_code = 409


class UnprocessableError(SandboxifyError):
    status_code = 422


class GitOperationError(SandboxifyError):
    status_code = 400


class DockerOperationError(SandboxifyError):
    status_code = 500
