from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CreateSandboxRequest:
    frontend_branch: str
    backend_branch: str
    port: int


@dataclass(frozen=True)
class ContainerNames:
    frontend: str
    backend: str


@dataclass
class SandboxRecord:
    sandbox_id: str
    status: str
    port: int
    url: str
    frontend_branch: str
    backend_branch: str
    network_name: str
    frontend_image: str
    backend_image: str
    containers: ContainerNames
    root_dir: Path
    frontend_dir: Path
    backend_dir: Path

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.sandbox_id,
            "status": self.status,
            "port": self.port,
            "url": self.url,
            "containers": {
                "frontend": self.containers.frontend,
                "backend": self.containers.backend,
            },
            "frontend_branch": self.frontend_branch,
            "backend_branch": self.backend_branch,
        }
