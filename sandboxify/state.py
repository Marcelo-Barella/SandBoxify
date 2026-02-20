from threading import Lock

from sandboxify.errors import ConflictError
from sandboxify.models import SandboxRecord


class SandboxState:
    def __init__(self) -> None:
        self._lock = Lock()
        self._records: dict[str, SandboxRecord] = {}

    def list(self) -> list[SandboxRecord]:
        with self._lock:
            return list(self._records.values())

    def get(self, sandbox_id: str) -> SandboxRecord | None:
        with self._lock:
            return self._records.get(sandbox_id)

    def add(self, record: SandboxRecord) -> None:
        with self._lock:
            if record.sandbox_id in self._records:
                raise ConflictError(f"Sandbox {record.sandbox_id} already exists.")
            if any(existing.port == record.port for existing in self._records.values()):
                raise ConflictError(f"Port {record.port} is already assigned to another sandbox.")
            self._records[record.sandbox_id] = record

    def remove(self, sandbox_id: str) -> SandboxRecord | None:
        with self._lock:
            return self._records.pop(sandbox_id, None)

    def update_status(self, sandbox_id: str, status: str) -> None:
        with self._lock:
            record = self._records.get(sandbox_id)
            if record is None:
                return
            record.status = status
